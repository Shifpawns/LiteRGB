# Changelog

## 1.37
- GIF search: scroll down to load more results, instead of only the first 25.
- GIF search: larger previews with rounded corners in a tighter layout that adapts to the window size.
- GIF search: only the previews on screen are animated, so long result lists stay light.
- The Kraken LCD and Ajazz tabs show the last 5 images and GIFs you chose. Click one to use it again.

## 1.36
- Scimitar buttons: numpad keys (num0-num9, num+, num-, num*, num/, num., numenter, numlock) are in the new dropdown lists and work with Num Lock on or off. num+ used to be refused.
- Scimitar buttons: the DPI button can be set to any key too, and "dpi" can be put on any side button.

## 1.35
- New "Scimitar buttons" tab: choose what each of the 12 side buttons does (keys, combinations like ctrl+c, mouse4/mouse5 and media keys) and set your own DPI stages.

## 1.34
- Scimitar Elite Wireless SE: the 12 side buttons work again while LiteRGB controls the lighting. They type 1 to 9, 0, - and =, like the mouse does by default.
- Scimitar Elite Wireless SE: the DPI button cycles through 400, 800, 1200, 1600 and 3200 DPI.

## 1.33
- Support for the Corsair Scimitar Elite Wireless SE (logo, side and DPI light), wired and with the Slipstream dongle. The side buttons and DPI button keep their normal function.

## 1.32
- Starting as administrator now shows up as a single "LiteRGB" entry by Elias in Task Manager, instead of LiteRGB.exe with 4 processes. It also starts a bit faster.

## 1.31
- The Kraken LCD shows GIFs at up to 20 frames per second, at the same playback speed. Uses less CPU and memory with fast GIFs.

## 1.30
- Uses less CPU in the background.
- GIFs with sensors on the Kraken LCD are no longer redrawn every frame, only when a value changes.
- Temperatures are only read while the Kraken LCD shows them.
- Static colors are updated less often, animations stay smooth.
- New devices are found as soon as Windows sees them, instead of searching every 5 seconds.

## 1.29
- Faster startup with Windows when starting as administrator.

## 1.28
- Choose a style for the sensors over your image or GIF on the Kraken LCD: Bar, Gauge, Dual or Minimal.
- GPU temperature and load are shown on the Kraken LCD when available (NVIDIA, AMD or Intel).

## 1.27
- LEDs always turn off when Windows shuts down. The setting now only applies to sleep.

## 1.26
- New "What's new" button in Settings shows a summary of every update since your version.
- The update message no longer shows a raw GitHub link.

## 1.25
- Motherboard RGB (Gigabyte and MSI) now also turns off its stored effect on shutdown and sleep, so fans on motherboard headers stay dark while the PC is off.

## 1.24
- More reliable LED blackout when Windows shuts down: LiteRGB is notified earlier and listens to more shutdown signals.
- The log now shows when Windows shuts down and when the LEDs were turned off.

## 1.23
- LiteRGB now shows up in Task Manager under Startup apps, also when it starts as administrator.
- Disabling it in Task Manager is respected.
- The exe now has a name and publisher in Windows.

## 1.22
- Autostart is more reliable and repairs itself when the exe is moved.
- New option to start as administrator without a UAC prompt.

## 1.21
- Unchanged NZXT colors are resent once a minute instead of every 2 seconds.

## 1.20
- GIFs in the search window are animated.
- Search results load faster.

## 1.19
- GIF search works without your own API key.

## 1.18
- Search GIFs (GIPHY) for the Kraken LCD and the Ajazz screen.
- Animated preview of the image on the Ajazz screen tab.
