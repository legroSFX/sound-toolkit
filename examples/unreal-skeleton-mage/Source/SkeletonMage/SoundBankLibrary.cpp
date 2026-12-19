#include "SoundBankLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "UObject/UObjectGlobals.h"

TFunction<void(const FString&, const FString&, float, float)> USoundBankLibrary::OnPlayed;

namespace
{
	TMap<FName, TArray<USoundWave*>> GEvents;
	TMap<FName, int32> GLast;

	TArray<USoundWave*>& Variants(FName Event)
	{
		if (TArray<USoundWave*>* Found = GEvents.Find(Event)) return *Found;
		TArray<USoundWave*>& List = GEvents.Add(Event);
		for (int32 i = 1; i <= 16; i++)
		{
			const FString Name = FString::Printf(TEXT("%s_%02d"), *Event.ToString(), i);
			const FString Path = FString::Printf(TEXT("/Game/Audio/%s.%s"), *Name, *Name);
			if (USoundWave* W = Cast<USoundWave>(StaticLoadObject(USoundWave::StaticClass(), nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet)))
			{
				W->AddToRoot();
				List.Add(W);
			}
		}
		return List;
	}
}

void USoundBankLibrary::PlayEvent(UObject* WorldContextObject, FName EventName)
{
	TArray<USoundWave*>& List = Variants(EventName);
	if (List.Num() == 0)
	{
		UE_LOG(LogTemp, Warning, TEXT("SoundBank: no sound for event %s"), *EventName.ToString());
		return;
	}
	int32 i = FMath::RandRange(0, List.Num() - 1);
	if (List.Num() > 1)
	{
		const int32* Prev = GLast.Find(EventName);
		if (Prev && *Prev == i) i = (i + 1 + FMath::RandRange(0, List.Num() - 2)) % List.Num();
	}
	GLast.Add(EventName, i);
	const float Pitch = FMath::FRandRange(0.97f, 1.03f);
	const float Db = FMath::FRandRange(-1.f, 0.f);
	UGameplayStatics::PlaySound2D(WorldContextObject, List[i], FMath::Pow(10.f, Db / 20.f), Pitch);
	if (OnPlayed) OnPlayed(EventName.ToString(), List[i]->GetName(), Pitch, Db);
}
