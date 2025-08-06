# yplay - The YouTube Audio Player with Vocal Isolation

`yplay` is a command-line tool for playing audio from YouTube links, with a special feature to isolate and play only the vocal tracks from your favorite songs.

It's designed for users who want a quick way to listen to music from the terminal and for those interested in hearing isolated vocal tracks without the background instrumentation.

## Features

- **Play from Link:** Instantly play audio from any YouTube link.
- **Persistent Playlist:** Add links to a local playlist for easy access.
- **Vocal Isolation:** Uses Spleeter to separate vocals from accompaniment.
- **Smart Caching:** Automatically caches the results of vocal separation, making subsequent plays instantaneous and saving system resources.
- **Flexible Playback:** Play songs in order or shuffle your playlist.

## Setup and Installation

To get `yplay` working, you need to install its core dependencies.

### 1. System Dependencies

First, ensure the following command-line tools are installed on your system. You can use your system's package manager (e.g., `apt` on Debian/Ubuntu).

```bash
sudo apt update
sudo apt install python3 python3-pip ffmpeg mpv
```

### 2. Project Dependencies

Next, install the required Python packages:

```bash
pip3 install yt-dlp spleeter
```

### 3. Make the Script Executable

Finally, make the `yplay` script executable so you can run it easily:

```bash
chmod +x youtube_player.py
```

## Usage

`yplay` is controlled via the command line with simple commands.

### Add a Song to Your Playlist

```bash
./youtube_player.py add <youtube_link>
# Example:
./youtube_player.py add https://www.youtube.com/watch?v=dQw4w9WgXcQ
```

### Play from Your Playlist

To play a random song from your list:

```bash
./youtube_player.py play
```

To play songs in the order they were added:

```bash
./youtube_player.py play --ordered
```

### Play a Specific Link

```bash
./youtube_player.py play <youtube_link>
```

### Isolate and Play Vocals

This is the script's most powerful feature. The first time you run this on a song, it will download and process it. Subsequent plays will use the cache and be instant.

```bash
# From a specific link
./youtube_player.py play --vocals-only <youtube_link>

# From your playlist (randomly)
./youtube_player.py play --vocals-only
```

While a song is playing, you can press `Enter` to skip to the next one, or type `q` and press `Enter` to quit.
