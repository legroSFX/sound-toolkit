using UnrealBuildTool;
public class SkeletonMageTarget : TargetRules
{
	public SkeletonMageTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V2;
		ExtraModuleNames.Add("SkeletonMage");
	}
}
