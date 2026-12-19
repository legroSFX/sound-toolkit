#include "DemoGameMode.h"
#include "DemoHUD.h"

ADemoGameMode::ADemoGameMode()
{
	HUDClass = ADemoHUD::StaticClass();
	DefaultPawnClass = nullptr;
}
