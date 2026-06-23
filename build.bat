@echo off
echo Building Dark Music...
pyinstaller ^
  --noconfirm ^
  --onefile ^
  --windowed ^
  --icon="dark_music.ico" ^
  --name="Dark Music" ^
  --add-binary "ffmpeg.exe;." ^
  --add-binary "ffprobe.exe;." ^
  anime_red_downloader.py
echo.
echo Done! Check the dist\ folder
pause