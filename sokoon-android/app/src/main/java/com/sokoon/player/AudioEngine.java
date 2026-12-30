package com.sokoon.player;

import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Sample-clock based polyphonic synthesizer.
 *
 * All score tracks are flattened and sorted by ScoreParser. Each event is
 * converted to an output-frame position once, then mixed at that exact frame.
 * A fixed voice pool avoids creating thousands of short-lived objects while
 * playback is running.
 */
public final class AudioEngine {
    public interface Listener { void onFinished(); }

    static final int SAMPLE_RATE = 44100;
    static final int RENDER_BLOCK_FRAMES = 512;
    static final int MAX_POLYPHONY = 64;

    private final AtomicBoolean running = new AtomicBoolean(false);
    private volatile boolean paused = false;
    private volatile float masterVolume = 0.78f;
    private volatile long renderedFrames = 0;
    private volatile AudioTrack track;
    private volatile Thread worker;
    private Listener listener;

    public synchronized void setListener(Listener listener) { this.listener = listener; }
    public void setVolume(float value) { masterVolume = Math.max(0f, Math.min(1f, value)); }
    public float getVolume() { return masterVolume; }
    public long getPositionMillis() { return renderedFrames * 1000L / SAMPLE_RATE; }
    public boolean isPlaying() { return running.get() && !paused; }

    public synchronized void play(ScoreParser.Score score) {
        stop();
        renderedFrames = 0;
        paused = false;

        int minBytes = AudioTrack.getMinBufferSize(
            SAMPLE_RATE, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
        if (minBytes <= 0) minBytes = RENDER_BLOCK_FRAMES * 4 * 4;
        int bufferBytes = Math.max(minBytes, RENDER_BLOCK_FRAMES * 4 * 4);

        AudioAttributes attributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
            .build();
        AudioFormat format = new AudioFormat.Builder()
            .setSampleRate(SAMPLE_RATE)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
            .build();

        AudioTrack created = new AudioTrack(attributes, format, bufferBytes,
            AudioTrack.MODE_STREAM, AudioManager.AUDIO_SESSION_ID_GENERATE);
        if (created.getState() != AudioTrack.STATE_INITIALIZED) {
            created.release();
            throw new IllegalStateException("تعذر تهيئة محرك الصوت في الهاتف.");
        }

        track = created;
        running.set(true);
        worker = new Thread(() -> renderLoop(score, created), "Sokoon-Audio");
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
        AudioTrack current = track;
        if (current != null) {
            // pause interrupts a blocking write; the render thread owns final release.
            try { current.pause(); } catch (Exception ignored) {}
        }
        Thread oldWorker = worker;
        worker = null;
        if (oldWorker != null && oldWorker != Thread.currentThread()) {
            try { oldWorker.join(900); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }
        if (oldWorker == null && current != null) {
            try { current.release(); } catch (Exception ignored) {}
            if (track == current) track = null;
        }
    }

    private void renderLoop(ScoreParser.Score score, AudioTrack local) {
        Mixer mixer = new Mixer(score, SAMPLE_RATE);
        short[] pcm = new short[RENDER_BLOCK_FRAMES * 2];
        boolean completedNaturally = false;
        try {
            local.play();
            while (running.get()) {
                if (paused) {
                    sleepBriefly();
                    continue;
                }

                int frames = mixer.render(pcm, RENDER_BLOCK_FRAMES, masterVolume);
                if (frames <= 0) break;

                // Keep a partially written block until it has been fully queued.
                // AudioTrack may return a short write when pause() interrupts WRITE_BLOCKING.
                int totalSamples = frames * 2;
                int offset = 0;
                while (offset < totalSamples && running.get()) {
                    if (paused) {
                        sleepBriefly();
                        continue;
                    }
                    int written = local.write(pcm, offset, totalSamples - offset, AudioTrack.WRITE_BLOCKING);
                    if (written < 0) {
                        if (written == AudioTrack.ERROR_DEAD_OBJECT)
                            throw new IllegalStateException("انقطع مسار الصوت في Android.");
                        throw new IllegalStateException("تعذرت كتابة الصوت: " + written);
                    }
                    if (written == 0) {
                        sleepBriefly();
                    } else {
                        offset += written;
                    }
                }

                if (!running.get()) break;
                renderedFrames = mixer.getFramePosition();
                if (mixer.isFinished()) {
                    completedNaturally = true;
                    break;
                }
            }
        } catch (Exception ignored) {
            // Playback errors are contained; the UI/service remains alive.
        } finally {
            running.set(false);
            paused = false;
            try { local.pause(); } catch (Exception ignored) {}
            try { local.flush(); } catch (Exception ignored) {}
            try { local.stop(); } catch (Exception ignored) {}
            try { local.release(); } catch (Exception ignored) {}
            if (track == local) track = null;
            if (worker == Thread.currentThread()) worker = null;
            Listener callback = listener;
            if (completedNaturally && callback != null) callback.onFinished();
        }
    }

    private static void sleepBriefly() {
        try { Thread.sleep(4); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    /**
     * Shared offline/real-time mixer. The event queue is flattened, sorted and
     * frame-quantized once. Events with identical startFrame are all activated
     * before that output frame is mixed, so they begin sample-synchronously.
     */
    static final class Mixer {
        private final ScoreParser.Score score;
        private final int sampleRate;
        private final long[] eventStartFrames;
        private final Voice[] voices = new Voice[MAX_POLYPHONY];
        private int eventCursor = 0;
        private long framePosition = 0;
        private long voiceSerial = 0;
        private int stolenVoiceCount = 0;
        private double limiterGain = 1.0;

        Mixer(ScoreParser.Score score, int sampleRate) {
            this.score = score;
            this.sampleRate = sampleRate;
            this.eventStartFrames = new long[score.events.size()];
            for (int i = 0; i < score.events.size(); i++) {
                eventStartFrames[i] = Math.max(0L,
                    Math.round(score.events.get(i).startSeconds * sampleRate));
            }
            for (int i = 0; i < voices.length; i++) voices[i] = new Voice();
        }

        long getFramePosition() { return framePosition; }
        int getStolenVoiceCount() { return stolenVoiceCount; }

        boolean isFinished() {
            if (eventCursor < score.events.size()) return false;
            for (Voice voice : voices) if (voice.active) return false;
            return true;
        }

        int render(short[] output, int requestedFrames, float volume) {
            int frames = Math.max(0, Math.min(requestedFrames, output.length / 2));
            int outFrame = 0;

            while (outFrame < frames) {
                // One scheduling pass per event boundary, not once per sample.
                while (eventCursor < score.events.size() &&
                       eventStartFrames[eventCursor] <= framePosition) {
                    startVoice(score.events.get(eventCursor));
                    eventCursor++;
                }

                int segmentFrames = frames - outFrame;
                if (eventCursor < score.events.size()) {
                    long untilNextEvent = eventStartFrames[eventCursor] - framePosition;
                    if (untilNextEvent > 0)
                        segmentFrames = (int)Math.min(segmentFrames, untilNextEvent);
                }
                if (segmentFrames <= 0) continue;

                int segmentEnd = outFrame + segmentFrames;
                while (outFrame < segmentEnd) {
                    double left = 0.0;
                    double right = 0.0;
                    for (Voice voice : voices) {
                        if (!voice.active) continue;
                        float sample = voice.nextSample(sampleRate);
                        left += sample * (voice.pan > 0 ? 1.0 - voice.pan : 1.0);
                        right += sample * (voice.pan < 0 ? 1.0 + voice.pan : 1.0);
                    }

                    double outputPeak = Math.max(Math.abs(left), Math.abs(right)) *
                        Math.max(0.0, volume) * 1.22;
                    double targetGain = outputPeak > 0.88 ? 0.88 / outputPeak : 1.0;
                    double coefficient = targetGain < limiterGain ? 0.24 : 0.0018;
                    limiterGain += (targetGain - limiterGain) * coefficient;

                    double gain = Math.max(0.0, volume) * 1.22 * limiterGain;
                    left = softClip(left * gain);
                    right = softClip(right * gain);
                    output[outFrame * 2] = (short)(Math.max(-1.0, Math.min(1.0, left)) * 32767.0);
                    output[outFrame * 2 + 1] = (short)(Math.max(-1.0, Math.min(1.0, right)) * 32767.0);

                    outFrame++;
                    framePosition++;
                }
            }
            return frames;
        }

        private static double softClip(double value) {
            // Fast rational approximation of tanh, suitable for every audio sample.
            double square = value * value;
            return value * (27.0 + square) / (27.0 + 9.0 * square);
        }

        private void startVoice(ScoreParser.Event event) {
            Voice selected = null;
            for (Voice voice : voices) {
                if (!voice.active) { selected = voice; break; }
            }
            if (selected == null) {
                // Steal the quietest voice; for ties, replace the oldest one.
                selected = voices[0];
                for (int i = 1; i < voices.length; i++) {
                    Voice candidate = voices[i];
                    if (candidate.eventVolume < selected.eventVolume ||
                        (candidate.eventVolume == selected.eventVolume && candidate.serial < selected.serial)) {
                        selected = candidate;
                    }
                }
                stolenVoiceCount++;
            }
            selected.start(event, sampleRate, ++voiceSerial);
        }
    }

    /** Reusable voice slot; triggering a new note resets it instead of allocating. */
    static final class Voice {
        ScoreParser.Event event;
        boolean active = false;
        float pan;
        float eventVolume;
        long totalFrames;
        long age;
        long serial;
        int family;
        double phase;
        double phase2;
        long randomState;
        double baseHz;

        void start(ScoreParser.Event event, int sampleRate, long serial) {
            this.event = event;
            this.active = true;
            this.pan = event.pan;
            this.eventVolume = event.volume;
            this.totalFrames = Math.max(1L, (long)(event.durationSeconds * sampleRate));
            this.age = 0L;
            this.serial = serial;
            this.family = InstrumentCatalog.family(event.instrument);
            this.phase = 0.0;
            this.phase2 = 0.0;
            this.baseHz = event.frequency;
            this.randomState = ((long)(event.frequency * 997.0) ^ serial) + 0x1234abcdL;
        }

        boolean finished() { return !active; }

        float nextSample(int sampleRate) {
            if (!active) return 0f;
            double seconds = age / (double)sampleRate;
            double progress = age / (double)totalFrames;
            double envelope;

            if (family >= 20) {
                envelope = percussionEnvelope(event.instrument, event.note, seconds);
            } else if (family == 1 || family == 11) {
                envelope = Math.exp(-seconds * (family == 1 ? 3.4 : 2.1));
            } else if (family == 2 || family == 7 || family == 12 || family == 15) {
                double attack = Math.min(1.0, seconds /
                    Math.min(.7, Math.max(.035, event.durationSeconds * .22)));
                envelope = attack * (0.82 - 0.28 * progress);
            } else if (family == 3) {
                envelope = Math.min(1.0, seconds / .055) * (0.9 - .12 * progress);
            } else if (family == 4 || family == 8) {
                envelope = Math.min(1.0, seconds / .006) * Math.exp(-seconds * (family == 4 ? 2.8 : 3.8));
            } else if (family == 6) {
                envelope = Math.min(1.0, seconds / .012) * (0.92 - .18 * progress);
            } else {
                envelope = Math.min(1.0, seconds / .035) * (0.95 - .2 * progress);
            }

            // Short release ramp prevents clicks when a note ends.
            double remaining = (totalFrames - age) / (double)sampleRate;
            double release = Math.min(1.0, remaining / .035);
            envelope *= release;

            double value;
            if (family >= 20) {
                value = percussion(seconds);
            } else {
                double hz = baseHz;
                if (family == 2 || family == 5 || family == 9 || family == 12)
                    hz *= 1.0 + 0.0035 * Math.sin(2.0 * Math.PI * 5.0 * seconds);

                phase += 2.0 * Math.PI * hz / sampleRate;
                phase2 += 2.0 * Math.PI * hz * 2.01 / sampleRate;
                double fundamental = Math.sin(phase);
                double harmonic = Math.sin(phase2);
                switch (family) {
                    case 1: value = fundamental * .78 + harmonic * .16 + Math.sin(phase * 3.01) * .06; break;
                    case 2: value = saw(phase) * .48 + fundamental * .35 + harmonic * .17; break;
                    case 3: value = fundamental * .88 + Math.sin(phase * 3.0) * .09 + Math.sin(phase * 4.0) * .03; break;
                    case 4: value = fundamental * .58 + Math.sin(phase * 2.76) * .27 + Math.sin(phase * 4.1) * .15; break;
                    case 5: value = saw(phase) * .26 + fundamental * .57 + Math.sin(phase * 3.0) * .17; break;
                    case 6: value = triangle(phase) * .72 + fundamental * .28; break;
                    case 7: value = saw(phase) * .34 + fundamental * .48 + harmonic * .18; break;
                    case 8: value = fundamental * .68 + Math.sin(phase * 2.99) * .23 + Math.sin(phase * 5.01) * .09; break;
                    case 9: value = saw(phase) * .55 + triangle(phase) * .3 + fundamental * .15; break;
                    case 10: value = saw(phase) * .42 + fundamental * .58; break;
                    case 11: value = fundamental * .65 + Math.sin(phase * 3.93) * .24 + Math.sin(phase * 6.1) * .11; break;
                    case 12: value = saw(phase) * .45 + Math.sin(phase * 1.99) * .4 + Math.sin(phase * 3.01) * .15; break;
                    case 15: value = fundamental * .48 + Math.sin(phase * 2.0) * .27 + Math.sin(phase * 3.0) * .17 + Math.sin(phase * 5.0) * .08; break;
                    default: value = fundamental; break;
                }
            }

            age++;
            if (age >= totalFrames) active = false;
            return (float)(value * envelope * event.volume * .42);
        }

        private double percussion(double seconds) {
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
                double metallic = Math.sin(phase += 2.0 * Math.PI * 317 / sampleRate) * .22;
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
                phase += 2.0 * Math.PI * 185 / sampleRate;
                return (noise * .72 + Math.sin(phase) * .28) * Math.exp(-seconds * 9.5);
            }

            boolean kickHit = n.equals("kick") || n.equals("bass") || n.equals("dum") ||
                n.equals("doom") || n.equals("boom") || n.equals("low_boom");
            boolean kickInstrument = instrument.equals("kick_drum") ||
                instrument.equals("bass_drum") || instrument.equals("gran_cassa") ||
                instrument.equals("surdo");
            if (kickHit || kickInstrument) {
                double pitch = 48 + 105 * Math.exp(-seconds * 22);
                phase += 2.0 * Math.PI * pitch / sampleRate;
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
                phase += 2.0 * Math.PI * (pitch + 45 * Math.exp(-seconds * 15)) / sampleRate;
                double body = Math.sin(phase) * Math.exp(-seconds * 5.2);
                double slap = randomSigned() * Math.exp(-seconds * 16) * .38;
                return body * .72 + slap;
            }

            if (instrument.equals("timpani") || instrument.equals("taiko") ||
                instrument.equals("odaiko") || instrument.equals("nagara")) {
                double pitch = Math.max(65, baseHz) + 50 * Math.exp(-seconds * 14);
                phase += 2.0 * Math.PI * pitch / sampleRate;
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

        private static double saw(double phase) {
            double x = (phase / (2.0 * Math.PI)) % 1.0;
            return 2.0 * x - 1.0;
        }
        private static double triangle(double phase) {
            return 2.0 / Math.PI * Math.asin(Math.sin(phase));
        }
    }
}
