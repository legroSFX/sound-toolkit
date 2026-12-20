#include "SoundBankLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "UObject/UObjectGlobals.h"

TFunction<void(const FString&, const FString&, float, float)> USoundBankLibrary::OnPlayed;

namespace
{
	TMap<FName, TArray<USoundWave*>> GEvents;
	TMap<FName, int32> GLast;
	TMap<FName, TArray<int32>> GBags;   // takes not yet played in this round (shuffle bag)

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
	// Shuffle bag: every take plays once before any repeats; the first take of a new bag is never the one just played.
	TArray<int32>& Bag = GBags.FindOrAdd(EventName);
	if (Bag.Num() == 0)
	{
		for (int32 k = 0; k < List.Num(); k++) Bag.Add(k);
		for (int32 k = Bag.Num() - 1; k > 0; k--) Bag.Swap(k, FMath::RandRange(0, k));
		const int32* Prev = GLast.Find(EventName);
		if (List.Num() > 1 && Prev && Bag.Last() == *Prev) Bag.Swap(Bag.Num() - 1, FMath::RandRange(0, Bag.Num() - 2));
	}
	const int32 i = Bag.Pop();
	GLast.Add(EventName, i);
	const float Pitch = FMath::FRandRange(0.97f, 1.03f);
	const float Db = FMath::FRandRange(-1.f, 0.f);
	UGameplayStatics::PlaySound2D(WorldContextObject, List[i], FMath::Pow(10.f, Db / 20.f), Pitch);
	if (OnPlayed) OnPlayed(EventName.ToString(), List[i]->GetName(), Pitch, Db);
}
