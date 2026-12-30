package com.sokoon.player;

import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AudioEngine {
    public interface Listener { void onFinished(); }

    private static final int SAMPLE_RATE = 44100;
    private static final int BLOCK_FRAMES = 512;
    private final AtomicBoolean running = new AtomicBoolean(false);
    private volatile boolean paused = false;
    private volatile float masterVolume = 0.78f;
    private volatile long renderedFrames = 0;
    private volatile ScoreParser.Score score;
    private AudioTrack track;
    private Thread worker;
    private Listener listener;

    public synchronized void setListener(Listener listener) { this.listener = listener; }
    public void setVolume(float value) { masterVolume = Math.max(0f, Math.min(1f, value)); }
    public float getVolume() { return masterVolume; }
    public long getPositionMillis() { return renderedFrames * 1000L / SAMPLE_RATE; }
    public boolean isPlaying() { return running.get() && !paused; }

    public synchronized void play(ScoreParser.Score newScore) {
        stop();
        score = newScore;
        renderedFrames = 0;
        paused = false;
        running.set(true);
        int minBytes = AudioTrack.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        int bufferBytes = Math.max(minBytes, BLOCK_FRAMES * 4 * 4);
        AudioAttributes attributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
            .build();
        AudioFormat format = new AudioFormat.Builder()
            .setSampleRate(SAMPLE_RATE)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
            .build();
        track = new AudioTrack(attributes, format, bufferBytes,
            AudioTrack.MODE_STREAM, AudioManager.AUDIO_SESSION_ID_GENERATE);
        if (track.getState() != AudioTrack.STATE_INITIALIZED) {
            running.set(false);
            track.release();
            track = null;
            throw new IllegalStateException("تعذر تهيئة محرك الصوت في الهاتف.");
        }
        worker = new Thread(this::renderLoop, "Sokoon-Audio");
        worker.setPriority(Thread.MAX_PRIORITY);
        worker.start();
    }

    public synchronized void pause() {
        if (!running.get() || paused) return;
        paused = true;
        try { if (track != null) track.pause(); } catch (Exception ignored) {}
    }

    public synchronized void resume() {
        if (!running.get() || !paused) return;
        paused = false;
        try { if (track != null) track.play(); } catch (Exception ignored) {}
    }

    public synchronized void stop() {
        running.set(false);
        paused = false;
        AudioTrack old = track;
        track = null;
        if (old != null) {
            try { old.pause(); } catch (Exception ignored) {}
            try { old.flush(); } catch (Exception ignored) {}
            try { old.stop(); } catch (Exception ignored) {}
            // The render thread releases the track after its blocking write returns.
        }
        Thread oldWorker = worker;
        worker = null;
        if (oldWorker != null && oldWorker != Thread.currentThread()) {
            try { oldWorker.join(250); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }
    }

    private void renderLoop() {
        short[] pcm = new short[BLOCK_FRAMES * 2];
        List<Voice> voices = new ArrayList<>();
        List<ScoreParser.Event> events = score.events;
        int cursor = 0;
        long frame = 0;
        AudioTrack local = track;
        try {
            local.play();
            while (running.get()) {
                if (paused) {
                    try { Thread.sleep(12); } catch (InterruptedException ignored) {}
                    continue;
                }
                int out = 0;
                for (int i = 0; i < BLOCK_FRAMES; i++, frame++) {
                    double left = 0.0, right = 0.0;
                    while (cursor < events.size() &&
                        (long)(events.get(cursor).startSeconds * SAMPLE_RATE) <= frame) {
                        ScoreParser.Event event = events.get(cursor++);
                        if (voices.size() < 48) voices.add(new Voice(event, SAMPLE_RATE));
                    }
                    Iterator<Voice> iterator = voices.iterator();
                    while (iterator.hasNext()) {
                        Voice voice = iterator.next();
                        if (voice.finished()) { iterator.remove(); continue; }
                        float sample = voice.next();
                        float pan = voice.pan;
                        left += sample * (pan > 0 ? 1f - pan : 1f);
                        right += sample * (pan < 0 ? 1f + pan : 1f);
                    }
                    double volume = masterVolume;
                    left = Math.tanh(left * volume * 1.7);
                    right = Math.tanh(right * volume * 1.7);
                    pcm[out++] = (short)(left * 32767.0);
                    pcm[out++] = (short)(right * 32767.0);
                }
                int offset = 0;
                while (offset < pcm.length && running.get() && !paused) {
                    int written = local.write(pcm, offset, pcm.length - offset, AudioTrack.WRITE_BLOCKING);
                    if (written < 0) throw new IllegalStateException("خطأ في إخراج الصوت: " + written);
                    if (written == 0) break;
                    offset += written;
                }
                renderedFrames = frame;
                if (cursor >= events.size() && voices.isEmpty()) break;
            }
        } catch (Exception ignored) {
            // The service reports playback completion; device audio failures must not crash the app.
        } finally {
            running.set(false);
            try { local.pause(); } catch (Exception ignored) {}
            try { local.flush(); } catch (Exception ignored) {}
            try { local.stop(); } catch (Exception ignored) {}
            try { local.release(); } catch (Exception ignored) {}
            synchronized (this) { if (track == local) track = null; }
            Listener callback = listener;
            if (callback != null) callback.onFinished();
        }
    }

    private static final class Voice {
        final ScoreParser.Event event;
        final float pan;
        final long totalFrames;
        final int instrumentCode;
        double phase = 0;
        double phase2 = 0;
        long age = 0;
        long randomState;
        final double baseHz;

        Voice(ScoreParser.Event event, int sampleRate) {
            this.event = event;
            this.pan = event.pan;
            this.totalFrames = Math.max(1L, (long)(event.durationSeconds * sampleRate));
            this.baseHz = event.frequency;
            this.instrumentCode = code(event.instrument);
            this.randomState = (long)(event.frequency * 997.0) + 0x1234abcdL;
        }

        boolean finished() { return age >= totalFrames; }

        float next() {
            double t = age / (double)totalFrames;
            double seconds = age / (double)SAMPLE_RATE;
            double env;
            if (instrumentCode >= 20) {
                env = percussionEnvelope(event.note, seconds);
            } else if (instrumentCode == 1) {
                env = Math.exp(-seconds * (3.4 + 3.0 / Math.max(.15, event.durationSeconds)));
            } else if (instrumentCode == 2 || instrumentCode == 7) {
                double attack = Math.min(1.0, seconds / Math.min(.5, Math.max(.04, event.durationSeconds * .25)));
                env = attack * (0.72 + 0.28 * (1.0 - t));
            } else if (instrumentCode == 3) {
                env = Math.min(1.0, seconds / .045) * Math.exp(-seconds * 2.3);
            } else if (instrumentCode == 4) {
                env = Math.min(1.0, seconds / .09) * Math.exp(-seconds * 1.4);
            } else {
                env = Math.min(1.0, seconds / .025) * Math.exp(-seconds * 2.0);
            }

            double value;
            if (instrumentCode >= 20) {
                value = percussion(seconds, t);
            } else {
                double hz = baseHz;
                if (instrumentCode == 5) hz *= 1.0 + 0.006 * Math.sin(2 * Math.PI * 5.2 * seconds);
                phase += 2 * Math.PI * hz / SAMPLE_RATE;
                phase2 += 2 * Math.PI * hz * 2.01 / SAMPLE_RATE;
                double fundamental = Math.sin(phase);
                double harmonic = Math.sin(phase2);
                switch (instrumentCode) {
                    case 1: value = fundamental * .78 + harmonic * .16 + Math.sin(phase * 3.01) * .06; break;
                    case 2: value = saw(phase) * .48 + fundamental * .35 + harmonic * .17; break;
                    case 3: value = fundamental * .9 + Math.sin(phase * 3.0) * .1; break;
                    case 4: value = fundamental * .65 + Math.sin(phase * 2.76) * .25 + Math.sin(phase * 4.1) * .1; break;
                    case 5: value = fundamental * .95 + Math.sin(phase * 2.0) * .05; break;
                    case 6: value = triangle(phase) * .68 + fundamental * .32; break;
                    case 7: value = saw(phase) * .34 + fundamental * .5 + harmonic * .16; break;
                    case 8: value = Math.sin(phase) * .72 + Math.sin(phase * 3.0) * .2 + Math.sin(phase * 4.0) * .08; break;
                    case 9: value = triangle(phase) * .75 + fundamental * .25; break;
                    default: value = saw(phase) * .42 + fundamental * .58; break;
                }
            }
            age++;
            return (float)(value * env * event.volume * .42);
        }

        private double percussion(double seconds, double progress) {
            String n = event.note;
            if (n.equals("kick")) {
                double pitch = 45 + 95 * Math.exp(-seconds * 28);
                phase += 2 * Math.PI * pitch / SAMPLE_RATE;
                return Math.sin(phase) * Math.exp(-seconds * 8.0);
            }
            if (n.equals("tom")) {
                double pitch = 70 + 100 * Math.exp(-seconds * 12);
                phase += 2 * Math.PI * pitch / SAMPLE_RATE;
                return Math.sin(phase) * Math.exp(-seconds * 5.0);
            }
            double noise = randomSigned();
            if (n.equals("hat") || n.equals("hi-hat") || n.equals("hihat") || n.equals("ride") || n.equals("crash")) {
                double decay = n.equals("crash") ? 2.4 : n.equals("ride") ? 5.0 : 18.0;
                return noise * Math.exp(-seconds * decay) * .72;
            }
            if (n.equals("clap") || n.equals("snare")) {
                phase += 2 * Math.PI * 185 / SAMPLE_RATE;
                return (noise * .72 + Math.sin(phase) * .28) * Math.exp(-seconds * (n.equals("clap") ? 12 : 9));
            }
            return noise * Math.exp(-seconds * 10);
        }

        private double percussionEnvelope(String note, double seconds) {
            if (note.equals("crash")) return Math.exp(-seconds * 1.8);
            if (note.equals("ride")) return Math.exp(-seconds * 3.0);
            if (note.equals("hat") || note.equals("hi-hat") || note.equals("hihat")) return Math.exp(-seconds * 12);
            return Math.exp(-seconds * 5.0);
        }

        private double randomSigned() {
            randomState ^= randomState << 13;
            randomState ^= randomState >>> 7;
            randomState ^= randomState << 17;
            return ((randomState & 0x7fffffffL) / (double)0x3fffffffL) - 1.0;
        }

        private static double saw(double p) { double x = (p / (2 * Math.PI)) % 1.0; return 2.0 * x - 1.0; }
        private static double triangle(double p) { return 2.0 / Math.PI * Math.asin(Math.sin(p)); }

        private static int code(String instrument) {
            switch (instrument) {
                case "piano": return 1;
                case "strings": case "viola": case "cello": case "double_bass": return 2;
                case "flute": case "piccolo": return 3;
                case "bell": case "marimba": return 4;
                case "bass": return 6;
                case "pad": case "organ": case "harp": return 7;
                case "guitar": case "electric_guitar": case "acoustic_guitar": return 8;
                case "drums": case "percussion": return 20;
                case "brass": case "trumpet": case "trombone": case "saxophone": case "clarinet": case "oboe": return 9;
                default: return 10;
            }
        }
    }
}
