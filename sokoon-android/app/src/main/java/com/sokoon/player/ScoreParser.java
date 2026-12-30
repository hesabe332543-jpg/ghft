package com.sokoon.player;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class ScoreParser {
    private ScoreParser() {}

    public static final class Event {
        public final String instrument;
        public final String note;
        public final double frequency;
        public final double startSeconds;
        public final double durationSeconds;
        public final float volume;
        public final float pan;

        Event(String instrument, String note, double frequency, double startSeconds,
              double durationSeconds, float volume, float pan) {
            this.instrument = instrument;
            this.note = note;
            this.frequency = frequency;
            this.startSeconds = startSeconds;
            this.durationSeconds = durationSeconds;
            this.volume = volume;
            this.pan = pan;
        }
    }

    public static final class Score {
        public final String title;
        public final int bpm;
        public final int beatsPerBar;
        public final int bars;
        public final double durationSeconds;
        public final List<Event> events;
        public final String rawJson;

        Score(String title, int bpm, int beatsPerBar, int bars, double durationSeconds,
              List<Event> events, String rawJson) {
            this.title = title;
            this.bpm = bpm;
            this.beatsPerBar = beatsPerBar;
            this.bars = bars;
            this.durationSeconds = durationSeconds;
            this.events = Collections.unmodifiableList(events);
            this.rawJson = rawJson;
        }
    }

    private static final Map<String, String> ALIASES = new HashMap<>();
    private static final String[] INSTRUMENTS = {
        "piano","strings","violin","viola","cello","double_bass","flute","piccolo",
        "bell","bass","pad","choir","guitar","electric_guitar","acoustic_guitar",
        "brass","trumpet","trombone","saxophone","clarinet","oboe","organ","harp",
        "marimba","synth","drums","percussion"
    };
    static {
        ALIASES.put("string", "strings");
        ALIASES.put("violin", "strings");
        ALIASES.put("choir", "pad");
        ALIASES.put("chorus", "pad");
        ALIASES.put("synthpad", "pad");
        ALIASES.put("electricguitar", "electric_guitar");
        ALIASES.put("acousticguitar", "acoustic_guitar");
        ALIASES.put("drum", "drums");
    }

    public static Score parse(String raw) throws JSONException {
        if (raw == null || raw.trim().isEmpty()) throw new JSONException("الصق كود المقطوعة أولًا.");
        JSONObject root = new JSONObject(raw.trim());
        String title = root.optString("title", "مقطوعة جديدة").trim();
        if (title.isEmpty()) title = "مقطوعة جديدة";
        int bpm = root.has("bpm") ? root.getInt("bpm") : root.optInt("tempo", 80);
        int beatsPerBar = root.optInt("beatsPerBar", 4);
        if (bpm < 30 || bpm > 220) throw new JSONException("سرعة bpm يجب أن تكون بين 30 و220.");
        if (beatsPerBar < 1 || beatsPerBar > 16) throw new JSONException("beatsPerBar غير صالح.");
        JSONArray tracks = root.optJSONArray("tracks");
        if (tracks == null || tracks.length() == 0 || tracks.length() > 16)
            throw new JSONException("لم يتم العثور على مسارات موسيقية صالحة.");

        List<Event> events = new ArrayList<>();
        double maxBeat = 0;
        int totalNotes = 0;
        for (int ti = 0; ti < tracks.length(); ti++) {
            JSONObject track = tracks.getJSONObject(ti);
            String requested = track.optString("instrument", "").toLowerCase(Locale.ROOT).trim();
            String instrument = ALIASES.containsKey(requested) ? ALIASES.get(requested) : requested;
            if (!isSupported(instrument))
                throw new JSONException("الآلة غير مدعومة في المسار " + (ti + 1) + ": " + requested);
            double trackVolume = track.optDouble("volume", 0.5);
            if (trackVolume < 0 || trackVolume > 1) throw new JSONException("قيمة volume يجب أن تكون بين 0 و1.");
            JSONArray notes = track.optJSONArray("notes");
            if (notes == null || notes.length() == 0) throw new JSONException("المسار " + (ti + 1) + " لا يحتوي على نغمات.");
            for (int ni = 0; ni < notes.length(); ni++) {
                JSONObject note = notes.getJSONObject(ni);
                String noteName = note.optString("note", "").trim();
                if (noteName.isEmpty()) throw new JSONException("اسم النغمة مفقود.");
                boolean percussion = instrument.equals("drums") || instrument.equals("percussion");
                double frequency = percussion ? 110.0 : noteFrequency(noteName);
                double beat = note.optDouble("beat", -1);
                double length = note.optDouble("length", -1);
                if (beat < 0 || length <= 0 || length > 256)
                    throw new JSONException("موضع أو مدة نغمة غير صالحين في المسار " + (ti + 1) + ".");
                double velocity = note.optDouble("velocity", 1.0);
                double pan = note.optDouble("pan", 0.0);
                if (velocity < 0 || velocity > 1 || pan < -1 || pan > 1)
                    throw new JSONException("velocity أو pan خارج المجال المسموح.");
                maxBeat = Math.max(maxBeat, beat + length);
                double secondsPerBeat = 60.0 / bpm;
                events.add(new Event(instrument, noteName.toLowerCase(Locale.ROOT), frequency,
                    beat * secondsPerBeat, length * secondsPerBeat,
                    (float)(trackVolume * velocity), (float)pan));
                totalNotes++;
                if (totalNotes > 5000) throw new JSONException("الحد الأقصى هو 5000 نغمة في المقطوعة.");
            }
        }
        int bars = root.has("bars") ? root.getInt("bars") : (int)Math.ceil(maxBeat / beatsPerBar);
        if (bars < 1 || bars > 512) throw new JSONException("قيمة bars يجب أن تكون بين 1 و512.");
        double totalBeats = (double)bars * beatsPerBar;
        if (maxBeat > totalBeats + 0.0001) throw new JSONException("هناك نغمات تتجاوز طول المقطوعة. زد قيمة bars.");
        double duration = totalBeats * 60.0 / bpm;
        if (duration > 900) throw new JSONException("مدة المقطوعة تتجاوز 15 دقيقة.");
        events.sort(Comparator.comparingDouble(e -> e.startSeconds));
        return new Score(title, bpm, beatsPerBar, bars, duration, events, raw);
    }

    private static boolean isSupported(String name) {
        for (String item : INSTRUMENTS) if (item.equals(name)) return true;
        return false;
    }

    private static double noteFrequency(String name) throws JSONException {
        if (name.length() < 2) throw new JSONException("اسم النغمة غير صحيح: " + name);
        char letter = Character.toUpperCase(name.charAt(0));
        int semitone;
        switch (letter) {
            case 'C': semitone = 0; break; case 'D': semitone = 2; break;
            case 'E': semitone = 4; break; case 'F': semitone = 5; break;
            case 'G': semitone = 7; break; case 'A': semitone = 9; break;
            case 'B': semitone = 11; break;
            default: throw new JSONException("نغمة غير معروفة: " + name);
        }
        int index = 1;
        if (name.charAt(index) == '#') { semitone++; index++; }
        else if (name.charAt(index) == 'b') { semitone--; index++; }
        int octave;
        try { octave = Integer.parseInt(name.substring(index)); }
        catch (Exception e) { throw new JSONException("صيغة النغمة يجب أن تكون مثل C4 أو F#5."); }
        int midi = (octave + 1) * 12 + semitone;
        if (midi < 12 || midi > 119) throw new JSONException("النغمة خارج المجال: " + name);
        return 440.0 * Math.pow(2.0, (midi - 69) / 12.0);
    }
}
