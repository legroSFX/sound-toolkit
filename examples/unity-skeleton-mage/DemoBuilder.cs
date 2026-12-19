#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

// Run headless:  Unity.exe -batchmode -projectPath <proj> -executeMethod DemoBuilder.Run -demoOut <folder>
// (do not pass -nographics: frames are rendered)
public static class DemoBuilder
{
    public static void Run()
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        new GameObject("Demo").AddComponent<DemoRunner>();
        EditorSceneManager.SaveScene(scene, "Assets/Demo.unity");
        EditorApplication.EnterPlaymode();
    }
}
#endif
