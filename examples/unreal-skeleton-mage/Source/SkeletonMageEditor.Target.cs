using UnrealBuildTool;
public class SkeletonMageEditorTarget : TargetRules
{
	public SkeletonMageEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V2;
		ExtraModuleNames.Add("SkeletonMage");
	}
}
