# 🎬 YouTube Video & Music Downloader

**Smart YouTube Download Dashboard**
- Modern, fast, powerful and completely Persian user interface with an unparalleled user experience

---

<img width="1057" height="876" alt="Screenshot 2026-07-03 040337" src="https://github.com/user-attachments/assets/261e4ed5-7f44-4e01-8067-ef1fed3aa5db" />

---

## ✨ Features

- 🎨 **Stunning design** with professional dark and light themes
- 🌍 **Fully bilingual** (Farsi + English) with smart RTL support
- ⚡️ **Fast and smart download** with support for multiple simultaneous downloads
- ⏰ **Precise scheduling** + **Advanced download queue**
- 🎵 **High quality audio extraction** (up to 320kbps) with cover art & track metadata embedded in the MP3
- 📺 **Support 480p to 8K**
- 👁 **Pre-download preview**: thumbnail, title, channel, duration, views and the qualities that actually exist, with approximate sizes
- 💬 **Persian/English subtitles**, optionally embedded into the video
- ✂️ **Trim a segment** and remove in-video sponsors with **SponsorBlock**
- 📋 **Playlist item picker**, download history and finish notifications
- ⚙️ **Settings**: proxy, cookies from browser, parallel downloads and speed limit; all choices are remembered

---

### 🔥 Highlights

| Features | Description |
|--------------------|--------|
| **📥 Video Download** | 480p to 8K + Best Quality |
| **🎵 Audio Extraction** | MP3 with 128/192/320kbps Bitrate |
| **📋 Download Queue** | Add, View, Delete and Clear |
| **⏰ Schedule** | Automatically start downloading at the desired time |
| **⚙️ Smart Mode** | Automatically detect video or music |
| **⏸️ Pause and Resume** | Smart Pause/Resume |
| **👁 Preview** | Real qualities & approx. sizes before downloading |
| **💬 Subtitles** | Persian/English, embedded or as a file |
| **🎧 Music cover** | Artwork & tags inside the MP3 |
| **✂️ Trim & SponsorBlock** | Only the part you want, no in-video sponsors |
| **🕘 History** | Reopen previous files/folders |
| **🌙 Dual Theme** | Beautiful Dark & ​​Light Mode |
| **🛡 Console-Free** | Clean and Professional Windows Performance |

---

## 🚀 Install and Run

### Easy Method (Recommended)
- Go to **[Releases](https://github.com/AbadanVpn/YouTube-Downloader/releases)** page on GitHub.
- Download and extract the ready-made **`.zip`** file and run the software.
- **No need to install Python or additional libraries!**

---

### 📱 How to use
- Enter (or paste) the link of the YouTube video, music or playlist.
- Select the save path.
- Select the **Video** or **Audio** mode and the desired quality.
- Click **Start Download** or use **Add to Queue**.
- Use **Schedule** for future downloads.
- **Pause, resume, stop and manage multiple downloads** are all easily accessible

---

### 🌅 User interface

- Minimal and modern dashboard
- Neat and readable cards
- Live display of speed, percentage and content title
- Beautiful and functional download queue management window
- Custom SVG icons and smooth animations

---

### ⚙️Technologies used

- PySide6 — Powerful and native-like user interface
- yt-dlp — The most powerful YouTube download core
- FFmpeg — Professional audio and video processing (with the program)
- Python Threading — Manage simultaneous and stable downloads
- PyInstaller — Convert to .exe executable file

---

### ❕ Notes:
- This project is written entirely with AI
- To download a whole playlist, paste the playlist link itself; a watch link that only carries `&list=` downloads just that one video.
- Pause/resume and stop apply during transfer and between playlist items; the final FFmpeg merge/convert step cannot be paused. Stopping keeps the partial (`.part`) file and the next download resumes from it.
- Keep `ffmpeg.exe` and `ffprobe.exe` next to the app (they are included in the release zip).
- The preview needs network access; if it fails you can still download and pick quality manually. Shown sizes are approximate.
- Subtitles download only when they exist for that video/language (manual or automatic captions); missing subtitles never break the main download.
- Precise trimming can be slower because the cut points are re-encoded.
- The app never reads or exports browser cookies itself; yt-dlp reads them directly from the browser. Close the browser first; on Windows Chrome/Edge may fail and Firefox is most reliable.
- A proxy without a password is stored on this computer; a proxy with a password is kept only until the app closes and is never saved.
