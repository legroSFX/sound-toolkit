using System.Collections.Generic;
using UnityEngine;

// Plays sound events from Resources/Audio. Files are named <event>_01, <event>_02, ...
// Each play picks a random variant (never the same twice in a row) with small pitch/volume jitter.
public class SoundManager : MonoBehaviour
{
    public static SoundManager Instance { get; private set; }
    // Optional hook for tests/tools: (event, clip name, pitch, volume in dB).
    public static System.Action<string, string, float, float> Played;

    readonly Dictionary<string, List<AudioClip>> events = new Dictionary<string, List<AudioClip>>();
    readonly Dictionary<string, List<int>> bags = new Dictionary<string, List<int>>();
    readonly Dictionary<string, int> last = new Dictionary<string, int>();
    // Optional: assign an AudioMixerGroup (e.g. Master/SFX) so the game's mixer controls these sounds.
    public UnityEngine.Audio.AudioMixerGroup output;
    public int poolSize = 12;
    AudioSource[] pool;
    int next;

    void Awake()
    {
        Instance = this;
        // One AudioSource per simultaneous sound: pitch belongs to the source, so a shared source would re-pitch sounds that are still playing.
        pool = new AudioSource[Mathf.Max(1, poolSize)];
        for (int k = 0; k < pool.Length; k++)
        {
            pool[k] = gameObject.AddComponent<AudioSource>();
            pool[k].playOnAwake = false;
            pool[k].outputAudioMixerGroup = output;
        }
        foreach (var clip in Resources.LoadAll<AudioClip>("Audio"))
        {
            int cut = clip.name.LastIndexOf('_');
            string ev = cut > 0 ? clip.name.Substring(0, cut) : clip.name;
            if (!events.TryGetValue(ev, out var list)) events[ev] = list = new List<AudioClip>();
            list.Add(clip);
        }
        foreach (var l in events.Values) l.Sort((a, b) => string.CompareOrdinal(a.name, b.name));
    }

    public int VariantCount(string ev) => events.TryGetValue(ev, out var l) ? l.Count : 0;

    public AudioClip PickClip(string ev)
    {
        if (!events.TryGetValue(ev, out var list) || list.Count == 0) return null;
        // Shuffle bag: every take plays once before any repeats; the first take of a new bag is never the one just played.
        if (!bags.TryGetValue(ev, out var bag)) bags[ev] = bag = new List<int>();
        if (bag.Count == 0)
        {
            for (int k = 0; k < list.Count; k++) bag.Add(k);
            for (int k = bag.Count - 1; k > 0; k--) { int j = Random.Range(0, k + 1); (bag[k], bag[j]) = (bag[j], bag[k]); }
            if (list.Count > 1 && last.TryGetValue(ev, out int p) && bag[bag.Count - 1] == p)
            { int j = Random.Range(0, bag.Count - 1); (bag[bag.Count - 1], bag[j]) = (bag[j], bag[bag.Count - 1]); }
        }
        int i = bag[bag.Count - 1]; bag.RemoveAt(bag.Count - 1);
        last[ev] = i;
        return list[i];
    }

    // First idle source; when all are busy, reuse the one that was started longest ago.
    AudioSource FreeSource()
    {
        for (int k = 0; k < pool.Length; k++)
        {
            var s = pool[(next + k) % pool.Length];
            if (!s.isPlaying) { next = (next + k + 1) % pool.Length; return s; }
        }
        var steal = pool[next]; next = (next + 1) % pool.Length; return steal;
    }

    public static void Play(string ev)
    {
        if (Instance == null) return;
        var clip = Instance.PickClip(ev);
        if (clip == null) { Debug.LogWarning("No sound for event: " + ev); return; }
        float pitch = Random.Range(0.97f, 1.03f), db = Random.Range(-1f, 0f);
        var src = Instance.FreeSource();
        src.pitch = pitch;
        src.volume = Mathf.Pow(10f, db / 20f);
        src.clip = clip;
        src.Play();
        Played?.Invoke(ev, clip.name, pitch, db);
    }
}
