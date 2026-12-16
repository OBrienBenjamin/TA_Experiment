TA experiment (Synch x Modality) - app version

1. Put your stimuli in the "media" folder, next to the app (this file's folder):
     media/Audio/   0_Top.wav  0_Bottom.wav  50_top.wav ...
     media/Video/   0_Top.mp4  0_Bottom.mp4  ...
     media/AV/      0_Top.mp4  0_Bottom.mp4  ...
     media/Volume/  bip.wav
   Values: 0, 50, 100, 150, 200, 250, 300, 350, 400, 450, each as _top and _bottom
   (optional extra practice value 75).
2. Start the app. Windows: TA_Experiment.exe.  macOS: TA_Experiment.app.
3. Fill in the form and press Start. ESC quits at any time.
4. Data are written to the "Responses" folder next to the app.

First launch
  Windows: if SmartScreen appears, click "More info" then "Run anyway".
  macOS:   right-click TA_Experiment.app, choose "Open", then "Open" again.
           If macOS says the app is damaged, run in Terminal:
             xattr -dr com.apple.quarantine /path/to/TA_Experiment.app
