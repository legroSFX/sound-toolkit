#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "DemoHUD.generated.h"

class UTexture2D;

// Pixel-art demo: a skeleton mage walks up to a slime, casts 3 fireballs, picks up the coin.
// All sounds go through USoundBankLibrary::PlayEvent. In capture mode it saves frames and events.json.
UCLASS()
class SKELETONMAGE_API ADemoHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void BeginPlay() override;
	virtual void DrawHUD() override;

private:
	struct FSheet { UTexture2D* Tex = nullptr; int32 W = 1, H = 1, N = 1; };
	struct FEv { float T; FString Ev, Clip; float Pitch, Db; };

	FSheet Mage, Fireball, Explosion, Slime, Coin, Bg;
	FSheet Load(const FString& File, int32 W, int32 H);
	void Draw(const FSheet& S, int32 Frame, float X, float Y, bool bFeetPivot);
	void Step(float Dt);
	void Enter(int32 NewPhase);
	void Play(const FString& Event);
	void Finish();

	float Clock = 0.f, PhaseT = 0.f, NextStep = 0.f, WalkFrom = 0.f, WalkTo = 0.f, WalkDur = 1.f;
	int32 Phase = 0, Shot = 0, Hp = 3, CastIndex = 0, DoneFrames = 0;
	float MageX = -95.f, SlimeX = 65.f, FbX = 0.f, FlashT = 0.f, ExplT = -1.f, ExplX = 0.f, CoinT = -1.f, CoinX = 0.f;
	bool bFb = false, bDead = false, bCoin = false;
	enum EMage { Idle, Walk, Cast0, Cast1 } MageState = Idle;
	FString OutDir, EvCast = TEXT("fireball_cast"), EvRelease = TEXT("fireball_release"), EvHit = TEXT("fireball_hit"), EvHurt = TEXT("slime_hurt"), EvDie = TEXT("slime_die");
	int32 Casts = 3;
	float PostWait = 1.0f, FlashDur = 0.18f, Cast0Dur = 0.3f, Cast1Dur = 0.25f;
	TArray<FEv> Log;
};
