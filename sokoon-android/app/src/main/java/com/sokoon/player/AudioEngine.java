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

    static final int SAMPLE_RATE = 44100;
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
    public long getPositionMillis() { return renderedFrames * 1000L / sampleRate; }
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

    static final class Voice {
        final ScoreParser.Event event;
        final float pan;
        final long totalFrames;
        final int instrumentCode;
        double phase = 0;
        double phase2 = 0;
        long age = 0;
        long randomState;
        final double baseHz;
        final int sampleRate;

        Voice(ScoreParser.Event event, int sampleRate) {
            this.event = event;
            this.pan = event.pan;
            this.totalFrames = Math.max(1L, (long)(event.durationSeconds * sampleRate));
            this.baseHz = event.frequency;
            this.sampleRate = sampleRate;
            this.instrumentCode = code(event.instrument);
            this.randomState = (long)(event.frequency * 997.0) + 0x1234abcdL;
        }

        boolean finished() { return age >= totalFrames; }

        float next() {
            double t = age / (double)totalFrames;
            double seconds = age / (double)sampleRate;
            double env;
            if (instrumentCode >= 20) {
                env = percussionEnvelope(event.instrument, event.note, seconds);
            } else if (instrumentCode == 1 || instrumentCode == 11) {
                env = Math.exp(-seconds * (instrumentCode == 1 ? 3.4 : 2.1));
            } else if (instrumentCode == 2 || instrumentCode == 7 || instrumentCode == 12 || instrumentCode == 15) {
                double attack = Math.min(1.0, seconds / Math.min(.7, Math.max(.035, event.durationSeconds * .22)));
                env = attack * (0.82 - 0.28 * t);
            } else if (instrumentCode == 3) {
                env = Math.min(1.0, seconds / .055) * (0.9 - .12 * t);
            } else if (instrumentCode == 4 || instrumentCode == 8) {
                double decay = instrumentCode == 4 ? 2.8 : 3.8;
                env = Math.min(1.0, seconds / .006) * Math.exp(-seconds * decay);
            } else if (instrumentCode == 6) {
                env = Math.min(1.0, seconds / .012) * (0.92 - .18 * t);
            } else {
                env = Math.min(1.0, seconds / .035) * (0.95 - .2 * t);
            }

            double value;
            if (instrumentCode >= 20) {
                value = percussion(seconds, t);
            } else {
                double hz = baseHz;
                if (instrumentCode == 2 || instrumentCode == 5 || instrumentCode == 9 || instrumentCode == 12)
                    hz *= 1.0 + 0.0035 * Math.sin(2 * Math.PI * 5.0 * seconds);
                phase += 2 * Math.PI * hz / sampleRate;
                phase2 += 2 * Math.PI * hz * 2.01 / sampleRate;
                double fundamental = Math.sin(phase);
                double harmonic = Math.sin(phase2);
                switch (instrumentCode) {
                    case 1: // acoustic piano-like struck string
                        value = fundamental * .78 + harmonic * .16 + Math.sin(phase * 3.01) * .06; break;
                    case 2: // bowed strings
                        value = saw(phase) * .48 + fundamental * .35 + harmonic * .17; break;
                    case 3: // airy flutes and whistles
                        value = fundamental * .88 + Math.sin(phase * 3.0) * .09 + Math.sin(phase * 4.0) * .03; break;
                    case 4: // bells, mallets and tuned metal/wood
                        value = fundamental * .58 + Math.sin(phase * 2.76) * .27 + Math.sin(phase * 4.1) * .15; break;
                    case 5: // reeds and double-reed winds
                        value = saw(phase) * .26 + fundamental * .57 + Math.sin(phase * 3.0) * .17; break;
                    case 6: // bass family
                        value = triangle(phase) * .72 + fundamental * .28; break;
                    case 7: // organs, pads and sustained textures
                        value = saw(phase) * .34 + fundamental * .48 + harmonic * .18; break;
                    case 8: // plucked strings: guitar, oud, koto, lute, etc.
                        value = fundamental * .68 + Math.sin(phase * 2.99) * .23 + Math.sin(phase * 5.01) * .09; break;
                    case 9: // brass
                        value = saw(phase) * .55 + triangle(phase) * .3 + fundamental * .15; break;
                    case 10: // electronic synthesizers
                        value = saw(phase) * .42 + fundamental * .58; break;
                    case 11: // electric keyboard / tine-like
                        value = fundamental * .65 + Math.sin(phase * 3.93) * .24 + Math.sin(phase * 6.1) * .11; break;
                    case 12: // free-reed instruments
                        value = saw(phase) * .45 + Math.sin(phase * 1.99) * .4 + Math.sin(phase * 3.01) * .15; break;
                    case 15: // choir / voice-like formants
                        value = fundamental * .48 + Math.sin(phase * 2.0) * .27 + Math.sin(phase * 3.0) * .17 + Math.sin(phase * 5.0) * .08; break;
                    default: value = fundamental; break;
                }
            }
            age++;
            return (float)(value * env * event.volume * .42);
        }

        private double percussion(double seconds, double progress) {
            String n = event.note.toLowerCase(java.util.Locale.ROOT);
            String instrument = event.instrument.toLowerCase(java.util.Locale.ROOT);

            boolean cymbalHit = n.equals("hat") || n.equals("hi-hat") || n.equals("hihat") ||
                n.equals("ride") || n.equals("crash") || n.equals("splash") ||
                n.equals("bell") || n.equals("jingle") || n.equals("chick");
            boolean cymbalInstrument = instrument.contains("cymbal") ||
                instrument.equals("gong") || instrument.equals("tam_tam") ||
                instrument.equals("riq") || instrument.equals("tambourine") ||
                instrument.equals("shaker") || instrument.equals("maracas") ||
                instrument.equals("cabasa") || instrument.equals("shekere") ||
                instrument.equals("caxixi") || instrument.equals("rainstick") ||
                instrument.equals("sleigh_bells") || instrument.equals("zills") ||
                instrument.equals("finger_cymbals") || instrument.equals("triangle") ||
                instrument.equals("cowbell") || instrument.equals("agogo");
            if (cymbalHit || (cymbalInstrument && !n.equals("kick") && !n.equals("snare") &&
                !n.equals("tom") && !n.equals("dum") && !n.equals("dha"))) {
                double noise = randomSigned();
                double decay = (n.equals("crash") || n.equals("splash") ||
                    instrument.equals("crash_cymbal") || instrument.equals("gong") ||
                    instrument.equals("tam_tam")) ? 2.0 :
                    (n.equals("ride") || instrument.equals("ride_cymbal")) ? 4.5 : 13.0;
                double metallic = Math.sin(phase += 2 * Math.PI * 317 / sampleRate) * .22;
                return (noise * .72 + metallic) * Math.exp(-seconds * decay);
            }

            boolean snareHit = n.equals("snare") || n.equals("clap") || n.equals("ta") ||
                n.equals("na") || n.equals("tin") || n.equals("tek") || n.equals("tak") ||
                n.equals("ka") || n.equals("rim") || n.equals("slap") || n.equals("tap");
            boolean snareInstrument = instrument.equals("snare_drum") ||
                instrument.equals("side_snare") || instrument.equals("claves") ||
                instrument.equals("woodblock") || instrument.equals("temple_blocks") ||
                instrument.equals("castanets") || instrument.equals("vibraslap") ||
                instrument.equals("ratchet") || instrument.equals("whip") ||
                instrument.equals("slapstick");
            if (snareHit || snareInstrument) {
                double noise = randomSigned();
                phase += 2 * Math.PI * (instrument.equals("triangle") ? 620 : 185) / sampleRate;
                return (noise * .72 + Math.sin(phase) * .28) * Math.exp(-seconds * 9.5);
            }

            boolean kickHit = n.equals("kick") || n.equals("bass") || n.equals("dum") ||
                n.equals("doom") || n.equals("boom") || n.equals("low_boom");
            boolean kickInstrument = instrument.equals("kick_drum") ||
                instrument.equals("bass_drum") || instrument.equals("gran_cassa") ||
                instrument.equals("surdo");
            if (kickHit || kickInstrument) {
                double start = instrument.equals("timpani") ? Math.max(55, baseHz) : 48;
                double pitch = start + 105 * Math.exp(-seconds * 22);
                phase += 2 * Math.PI * pitch / sampleRate;
                return Math.sin(phase) * Math.exp(-seconds * 7.5);
            }

            boolean handDrumNote = n.equals("tom") || n.equals("low") || n.equals("ge") ||
                n.equals("gum") || n.equals("dha") || n.equals("dhoom") ||
                n.equals("tun") || n.equals("open") || n.equals("tone") ||
                n.equals("floor_tom") || n.equals("high_tom") || n.equals("mid_tom");
            boolean handDrumInstrument = instrument.equals("tabla") ||
                instrument.equals("dayan") || instrument.equals("bayan") ||
                instrument.equals("darbuka") || instrument.equals("doumbek") ||
                instrument.equals("dumbek") || instrument.equals("dhol") ||
                instrument.equals("dholak") || instrument.equals("mridangam") ||
                instrument.equals("pakhawaj") || instrument.equals("conga") ||
                instrument.equals("bongo") || instrument.equals("cajon") ||
                instrument.equals("davul") || instrument.equals("tapan") ||
                instrument.equals("nagara") || instrument.equals("talking_drum") ||
                instrument.equals("frame_drum") || instrument.equals("bendir") ||
                instrument.equals("daf") || instrument.equals("dayereh") ||
                instrument.equals("kanjira") || instrument.equals("ghatam") ||
                instrument.equals("timbales") || instrument.equals("taiko") ||
                instrument.equals("odaiko") || instrument.equals("shime_daiko") ||
                instrument.equals("tsuzumi") || instrument.equals("pandeiro") ||
                instrument.equals("udu") || instrument.equals("rebolo") ||
                instrument.equals("repinique");
            if (handDrumNote || handDrumInstrument) {
                double pitch = (n.equals("dha") || n.equals("dum") || n.equals("ge") ||
                    n.equals("dhoom")) ? 95 : 155;
                phase += 2 * Math.PI * (pitch + 45 * Math.exp(-seconds * 15)) / sampleRate;
                double body = Math.sin(phase) * Math.exp(-seconds * 5.2);
                double slap = randomSigned() * Math.exp(-seconds * 16) * .38;
                return body * .72 + slap;
            }

            if (instrument.equals("timpani") || instrument.equals("taiko") ||
                instrument.equals("odaiko") || instrument.equals("nagara")) {
                double pitch = Math.max(65, baseHz) + 50 * Math.exp(-seconds * 14);
                phase += 2 * Math.PI * pitch / sampleRate;
                return Math.sin(phase) * Math.exp(-seconds * 5.5);
            }
            return randomSigned() * Math.exp(-seconds * 10);
        }

        private double percussionEnvelope(String instrument, String note, double seconds) {
            if (note.equals("crash") || note.equals("splash") ||
                instrument.equals("crash_cymbal") || instrument.equals("gong") ||
                instrument.equals("tam_tam") || instrument.equals("waterphone"))
                return Math.exp(-seconds * 1.8);
            if (note.equals("ride") || instrument.equals("ride_cymbal"))
                return Math.exp(-seconds * 4.0);
            if (note.equals("hat") || note.equals("hi-hat") || note.equals("hihat") ||
                instrument.equals("shaker") || instrument.equals("maracas") ||
                instrument.equals("cabasa") || instrument.equals("caxixi") ||
                instrument.equals("rainstick") || instrument.equals("sleigh_bells"))
                return Math.exp(-seconds * 12);
            if (note.equals("snare") || note.equals("clap") || instrument.equals("snare_drum"))
                return Math.exp(-seconds * 8.0);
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
            return InstrumentCatalog.family(instrument);
        }
    }
}
