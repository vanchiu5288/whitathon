using HandRange;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class BuildRange
{
    const string ScenePath = "Assets/HandRange/HandRange.unity";

    public static void CreateScene()
    {
        if (System.IO.File.Exists(ScenePath))
            throw new System.InvalidOperationException("HandRange scene already exists. Use BuildRange.Windows.");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var obj = new GameObject("Hand Range Camera");
        obj.tag = "MainCamera";
        var camera = obj.AddComponent<Camera>();
        camera.orthographic = true;
        camera.orthographicSize = 5;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.06f,.07f,.18f);
        camera.transform.position = new Vector3(0,0,-10);
        obj.AddComponent<HandGunReceiver>();
        obj.AddComponent<HandGunShooter>();
        var game = obj.AddComponent<RangeGame>();
        game.skyShader = Shader.Find("HandRange/Orbit");
        game.bodyShader = Shader.Find("HandRange/Pop");
        if (!game.skyShader || !game.bodyShader || ShaderUtil.ShaderHasError(game.skyShader)
            || ShaderUtil.ShaderHasError(game.bodyShader)) throw new System.Exception("Missing or invalid shaders");
        if (!EditorSceneManager.SaveScene(scene, ScenePath)) throw new System.Exception("Failed to save scene");
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
        PlayerSettings.companyName = "Whitathon";
        PlayerSettings.productName = "Hand Range";
        PlayerSettings.defaultScreenWidth = 1152;
        PlayerSettings.defaultScreenHeight = 648;
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
        PlayerSettings.resizableWindow = true;
        PlayerSettings.runInBackground = true;
        AssetDatabase.SaveAssets();
        Windows();
    }

    [MenuItem("Hand Range/Build Windows")]
    public static void Windows()
    {
        var result = BuildPipeline.BuildPlayer(new[] {ScenePath}, "Build/HandRange.exe",
                                                BuildTarget.StandaloneWindows64, BuildOptions.None);
        if (result.summary.result != BuildResult.Succeeded)
            throw new System.Exception("Hand Range build failed: " + result.summary.result);
    }
}
