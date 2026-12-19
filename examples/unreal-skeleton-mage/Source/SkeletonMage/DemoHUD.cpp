#include "DemoHUD.h"
#include "SoundBankLibrary.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "ImageUtils.h"
#include "UnrealClient.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "HAL/PlatformMisc.h"

namespace { const float kFps = 30.f; const float kCoinY = -58.f; }

ADemoHUD::FSheet ADemoHUD::Load(const FString& File, int32 W, int32 H)
{
	FSheet S; S.W = W; S.H = H;
	FString Dir = FPaths::ProjectDir() / TEXT("DemoArt");
	FParse::Value(FCommandLine::Get(), TEXT("artDir="), Dir);
	S.Tex = FImageUtils::ImportFileAsTexture2D(Dir / File);
	if (S.Tex)
	{
		S.Tex->Filter = TF_Nearest;
		S.Tex->AddressX = TA_Clamp; S.Tex->AddressY = TA_Clamp;
		S.Tex->UpdateResource();
		S.Tex->AddToRoot();
		S.N = FMath::Max(1, S.Tex->GetSizeX() / W);
	}
	else UE_LOG(LogTemp, Error, TEXT("DemoArt: cannot load %s"), *File);
	return S;
}

void ADemoHUD::BeginPlay()
{
	Super::BeginPlay();
	Mage = Load(TEXT("mage.png"), 24, 28);
	Fireball = Load(TEXT("fireball.png"), 16, 16);
	Explosion = Load(TEXT("explosion.png"), 32, 32);
	Slime = Load(TEXT("slime.png"), 24, 16);
	Coin = Load(TEXT("coin.png"), 8, 8);
	Bg = Load(TEXT("bg.png"), 320, 180);
	FParse::Value(FCommandLine::Get(), TEXT("demoOut="), OutDir);
	FString Theme; FParse::Value(FCommandLine::Get(), TEXT("theme="), Theme);
	if (Theme == TEXT("frost"))   // rapid-fire frost bolts, the slime stays frozen between hits and shatters on the last one
	{
		EvCast = TEXT("frostbolt_cast"); EvRelease = TEXT("frostbolt_release"); EvHit = TEXT("frostbolt_hit");
		EvHurt = TEXT("slime_freeze"); EvDie = TEXT("slime_shatter");
		Casts = 5; PostWait = 0.55f; FlashDur = 0.5f; Cast0Dur = 0.22f; Cast1Dur = 0.18f;
	}
	Hp = Casts;
	if (!OutDir.IsEmpty()) IFileManager::Get().MakeDirectory(*(OutDir / TEXT("frames")), true);
	USoundBankLibrary::OnPlayed = [this](const FString& Ev, const FString& Clip, float Pitch, float Db)
	{
		Log.Add({ Clock, Ev, Clip, Pitch, Db });
	};
}

void ADemoHUD::Play(const FString& Event) { USoundBankLibrary::PlayEvent(this, FName(*Event)); }

void ADemoHUD::Enter(int32 NewPhase)
{
	Phase = NewPhase; PhaseT = 0.f; NextStep = 0.f;
	switch (Phase)
	{
	case 1: MageState = Walk; WalkFrom = MageX; WalkTo = -35.f; WalkDur = 2.0f; break;
	case 2: MageState = Idle; break;
	case 3: MageState = Cast0; Play(EvCast); break;
	case 4: MageState = Cast1; bFb = true; FbX = MageX + 26.f; Play(EvRelease); break;
	case 5: MageState = Idle; break;
	case 7: bCoin = true; CoinT = 0.f; CoinX = SlimeX - 10.f; break;
	case 8: MageState = Walk; WalkFrom = MageX; WalkTo = CoinX - 10.f; WalkDur = 2.3f; break;
	case 9: MageState = Idle; break;
	}
}

void ADemoHUD::Step(float Dt)
{
	Clock += Dt; PhaseT += Dt;
	if (FlashT > 0.f) FlashT -= Dt;
	if (ExplT >= 0.f) { ExplT += Dt; if (ExplT * 16.f >= 6.f) ExplT = -1.f; }
	if (bCoin) CoinT += Dt;
	if (bFb) FbX += 130.f * Dt;

	auto Walking = [&]()
	{
		MageX = FMath::Lerp(WalkFrom, WalkTo, FMath::Min(PhaseT / WalkDur, 1.f));
		if (PhaseT >= NextStep) { Play(TEXT("footstep")); NextStep += 0.3f; }
	};

	switch (Phase)
	{
	case 0: if (PhaseT >= 0.8f) Enter(1); break;
	case 1: Walking(); if (PhaseT >= WalkDur) Enter(2); break;
	case 2: if (PhaseT >= 0.3f) Enter(3); break;
	case 3: if (PhaseT >= Cast0Dur) Enter(4); break;
	case 4: if (PhaseT >= Cast1Dur) Enter(5); break;
	case 5:
		if (bFb && FbX >= SlimeX - 8.f)
		{
			bFb = false; ExplT = 0.f; ExplX = SlimeX - 4.f;
			Play(EvHit); Hp--;
			if (Hp > 0) { Play(EvHurt); FlashT = FlashDur; }
			else { Play(EvDie); bDead = true; }
			Enter(6);
		}
		break;
	case 6:
		if (PhaseT >= (CastIndex < Casts - 1 ? PostWait : 0.8f)) { CastIndex++; Enter(CastIndex < Casts ? 3 : 7); }
		break;
	case 7: if (PhaseT >= 0.9f) Enter(8); break;
	case 8:
		Walking();
		if (PhaseT >= WalkDur) { Play(TEXT("coin_pickup")); bCoin = false; Enter(9); }
		break;
	case 9: if (PhaseT >= 1.2f) { Finish(); Enter(10); } break;
	case 10: if (++DoneFrames > 12) FPlatformMisc::RequestExit(false); break;
	}
}

void ADemoHUD::Finish()
{
	if (OutDir.IsEmpty()) return;
	FString J = TEXT("{\n \"events\": [\n");
	for (int32 i = 0; i < Log.Num(); i++)
	{
		const FEv& E = Log[i];
		J += FString::Printf(TEXT("  {\"t\": %.4f, \"ev\": \"%s\", \"clip\": \"%s\", \"pitch\": %.4f, \"db\": %.3f}%s\n"),
			E.T, *E.Ev, *E.Clip, E.Pitch, E.Db, i + 1 < Log.Num() ? TEXT(",") : TEXT(""));
	}
	J += FString::Printf(TEXT(" ],\n \"duration\": %.4f,\n \"fps\": 30\n}\n"), Clock);
	FFileHelper::SaveStringToFile(J, *(OutDir / TEXT("events.json")));
	UE_LOG(LogTemp, Display, TEXT("DEMO DONE frames=%d events=%d"), Shot, Log.Num());
}

void ADemoHUD::Draw(const FSheet& S, int32 Frame, float X, float Y, bool bFeetPivot)
{
	if (!S.Tex) return;
	const float Sc = Canvas->SizeY / 120.f;
	const float Sx = Canvas->SizeX * 0.5f + X * Sc;
	const float Sy = Canvas->SizeY * 0.5f - (Y + 30.f) * Sc;
	const float W = S.W * Sc, H = S.H * Sc;
	const float TW = (float)S.Tex->GetSizeX();
	Canvas->K2_DrawTexture(S.Tex, FVector2D(Sx - W * 0.5f, bFeetPivot ? Sy - H : Sy - H * 0.5f), FVector2D(W, H),
		FVector2D(Frame * S.W / TW, 0.f), FVector2D(S.W / TW, 1.f), FLinearColor::White, BLEND_Translucent);
}

void ADemoHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas || !GetWorld()) return;
	const float Dt = OutDir.IsEmpty() ? FMath::Min(GetWorld()->GetDeltaSeconds(), 0.1f) : 1.f / kFps;
	Step(Dt);

	Draw(Bg, 0, 0.f, 0.f, false);
	Draw(Slime, bDead ? 3 : (FlashT > 0.f ? 2 : (int32)(Clock * 2.5f) % 2), SlimeX, -60.f, true);
	if (bCoin) Draw(Coin, (int32)(CoinT * 10.f) % 4, CoinX, kCoinY + FMath::Abs(FMath::Sin(CoinT * 5.f)) * FMath::Max(0.f, 28.f - CoinT * 14.f), true);
	int32 MF = (int32)(Clock * 4.f) % 2;
	if (MageState == Walk) MF = 2 + (int32)(Clock * 6.f) % 2; else if (MageState == Cast0) MF = 4; else if (MageState == Cast1) MF = 5;
	Draw(Mage, MF, MageX, -60.f, true);
	if (bFb) Draw(Fireball, (int32)(Clock * 16.f) % 4, FbX, -42.f, false);
	if (ExplT >= 0.f) Draw(Explosion, FMath::Min(5, (int32)(ExplT * 16.f)), ExplX, -46.f, false);

	if (!OutDir.IsEmpty() && Phase < 10)
	{
		FScreenshotRequest::RequestScreenshot(OutDir / TEXT("frames") / FString::Printf(TEXT("f_%05d.png"), Shot), true, false);
		Shot++;
	}
}
