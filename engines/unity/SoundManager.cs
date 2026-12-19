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
    readonly Dictionary<string, int> last = new Dictionary<string, int>();
    AudioSource source;

    void Awake()
    {
        Instance = this;
        source = gameObject.AddComponent<AudioSource>();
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
        int i = Random.Range(0, list.Count);
        if (list.Count > 1 && last.TryGetValue(ev, out int p) && i == p) i = (i + 1 + Random.Range(0, list.Count - 1)) % list.Count;
        last[ev] = i;
        return list[i];
    }

    public static void Play(string ev)
    {
        if (Instance == null) return;
        var clip = Instance.PickClip(ev);
        if (clip == null) { Debug.LogWarning("No sound for event: " + ev); return; }
        float pitch = Random.Range(0.97f, 1.03f), db = Random.Range(-1f, 0f);
        Instance.source.pitch = pitch;
        Instance.source.PlayOneShot(clip, Mathf.Pow(10f, db / 20f));
        Played?.Invoke(ev, clip.name, pitch, db);
    }
}
