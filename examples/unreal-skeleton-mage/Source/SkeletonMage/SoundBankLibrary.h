#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "SoundBankLibrary.generated.h"

class USoundWave;

// Plays sound events from /Game/Audio. Assets are named <event>_01, <event>_02, ...
// Each call picks a random variant (never the same twice in a row) with small pitch/volume jitter.
// Blueprint: "Play Sound Bank Event". C++: USoundBankLibrary::PlayEvent(this, TEXT("fireball_hit"));
UCLASS()
class SKELETONMAGE_API USoundBankLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category = "SoundBank", meta = (WorldContext = "WorldContextObject"))
	static void PlayEvent(UObject* WorldContextObject, FName EventName);

	// Optional hook for tests/tools: (event, clip name, pitch, volume in dB).
	static TFunction<void(const FString&, const FString&, float, float)> OnPlayed;
};
