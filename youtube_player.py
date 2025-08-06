#!/usr/bin/env python3
import sys
import os
import random
import subprocess
import time
import argparse
import signal
import shutil
import shlex # Import shlex for proper shell quoting
import re # Import regex module

# Define the path to your Spleeter virtual environment
SPLEETER_VENV_PATH = os.path.expanduser("~/.yplay_spleeter_venv")

def run_command_in_venv(command_args):
    """Runs a command within the Spleeter virtual environment."""
    activate_script = os.path.join(SPLEETER_VENV_PATH, "bin", "activate")
    # Use shlex.quote to properly quote each argument for bash -c
    quoted_args = [shlex.quote(arg) for arg in command_args]
    full_command = ["bash", "-c", f"source {activate_script} && {" ".join(quoted_args)}"]
    return subprocess.run(full_command, capture_output=True, text=True)

def main():
    parser = argparse.ArgumentParser(description='Play YouTube audio from a list.')
    subparsers = parser.add_subparsers(dest='command', required=True)

    # Add command
    add_parser = subparsers.add_parser('add', help='Add a YouTube link to the list.')
    add_parser.add_argument('link', help='YouTube link to add.')

    # Play command
    play_parser = subparsers.add_parser('play', help='Play a YouTube audio.')
    play_parser.add_argument('link', nargs='?', help='Optional: Specific YouTube link to play. If not provided, plays from the list.')
    play_parser.add_argument('--ordered', '-o', action='store_true', help='Play songs in the order they appear in the list (only when playing from list).')
    play_parser.add_argument('--vocals-only', '-v', action='store_true', help='Process with Spleeter to play only vocals.')

    args = parser.parse_args()

    file_path = os.path.expanduser("~/.youtube_links.txt")
    spleeter_cache_dir = os.path.expanduser("~/.yplay_spleeter_cache")
    os.makedirs(spleeter_cache_dir, exist_ok=True)

    if args.command == "add":
        with open(file_path, "a") as f:
            f.write(args.link + "\n")
        print("Link added.")

    elif args.command == "play":
        links = [] # Initialize links to an empty list
        if not args.link: # Only load links if not playing a specific one
            if not os.path.exists(file_path):
                print("No links added yet. Use 'yplay add' to add links.")
                return
            with open(file_path, "r") as f:
                links = [line for line in f.read().splitlines() if line]
            if not links:
                print("Link file is empty. Use 'yplay add' to add links.")
                return

        process = None
        current_index = 0
        try:
            while True:
                current_link_to_play = None
                if args.link: # If a specific link was provided, play it and break
                    current_link_to_play = args.link
                else: # Playing from list
                    if args.ordered:
                        if current_index >= len(links):
                            print("Reached end of ordered list. Starting over.")
                            current_index = 0
                        current_link_to_play = links[current_index].strip()
                        current_index += 1
                    else:
                        current_link_to_play = random.choice(links).strip()
                
                audio_to_play = f"ytdl://{current_link_to_play}"
                if args.vocals_only:
                    print(f"\nProcessing vocals for: {current_link_to_play}")
                    # Use yt-dlp to get video ID and sanitize for filename
                    yt_dlp_info = subprocess.run(
                        ["yt-dlp", "--get-id", "--get-title", current_link_to_play],
                        capture_output=True, text=True
                    )
                    if yt_dlp_info.returncode != 0:
                        print(f"Error getting video info: {yt_dlp_info.stderr}")
                        if args.link: # If specific link failed, exit
                            break
                        else: # If playing from list, try next song
                            continue
                    
                    video_id = yt_dlp_info.stdout.strip().split('\n')[0]
                    sanitized_title = yt_dlp_info.stdout.strip().split('\n')[1]
                    sanitized_title = "".join(c for c in sanitized_title if c.isalnum() or c in (' ', '.', '_')).rstrip()
                    
                    output_dir = os.path.join(spleeter_cache_dir, sanitized_title.replace(" ", "_"))
                    vocals_file = os.path.join(output_dir, "vocals.wav")

                    if os.path.exists(vocals_file):
                        print(f"Using cached vocals for: {sanitized_title}")
                        audio_to_play = vocals_file
                    else:
                        # Clear the output directory for this video ID before downloading
                        if os.path.exists(output_dir):
                            shutil.rmtree(output_dir)
                        os.makedirs(output_dir, exist_ok=True)
                        
                        # Let yt-dlp decide the filename, but direct it to our output_dir
                        download_cmd = [
                            "yt-dlp",
                            "-x", # Extract audio
                            "--audio-format", "mp3",
                            "-o", os.path.join(output_dir, "% (title)s.%(ext)s"), # yt-dlp's default naming
                            current_link_to_play
                        ]
                        download_result = subprocess.run(download_cmd, capture_output=True, text=True)
                        
                        print("---" + " yt-dlp STDOUT ---")
                        print(download_result.stdout)
                        print("---" + " yt-dlp STDERR ---")
                        print(download_result.stderr)
                        print("---" + " End yt-dlp Output ---")

                        if download_result.returncode != 0:
                            print(f"Error downloading audio: {download_result.stderr}")
                            shutil.rmtree(output_dir, ignore_errors=True)
                            if args.link: break # If specific link failed, exit
                            else: continue # If playing from list, try next song
                        
                        # Parse yt-dlp output to find the actual downloaded filename
                        downloaded_file_match = re.search(r'Destination: (.*\.mp3)', download_result.stdout)
                        if not downloaded_file_match:
                            # Try another regex for cases where the output is different
                            downloaded_file_match = re.search(r'\[ExtractAudio\] Destination: (.*)', download_result.stdout)

                        if not downloaded_file_match:
                            print("Error: Could not determine downloaded audio filename from yt-dlp output.")
                            shutil.rmtree(output_dir, ignore_errors=True)
                            if args.link: break
                            else: continue
                        
                        temp_audio_file = downloaded_file_match.group(1)
                        
                        # Verify downloaded file exists
                        if not os.path.exists(temp_audio_file):
                            print(f"Error: Downloaded audio file not found at {temp_audio_file}")
                            shutil.rmtree(output_dir, ignore_errors=True)
                            if args.link: break # If specific link failed, exit
                            else: continue # If playing from list, try next song

                        print("Separating stems with Spleeter (this may take a while)...")
                        spleeter_cmd = [
                            "spleeter", "separate",
                            "-p", "spleeter:2stems", # Use 2-stem model
                            "-o", output_dir,
                            temp_audio_file # Input file as positional argument
                        ]
                        
                        # --- DEBUGGING: Print manual Spleeter command ---
                        manual_spleeter_cmd_args = [shlex.quote(arg) for arg in spleeter_cmd]
                        print(f"To debug Spleeter manually, run this in your terminal:\nsource {SPLEETER_VENV_PATH}/bin/activate && {" ".join(manual_spleeter_cmd_args)}")
                        # --- END DEBUGGING ---

                        spleeter_result = run_command_in_venv(spleeter_cmd)
                        
                        # --- DEBUGGING OUTPUT START ---
                        print("---" + " Spleeter STDOUT ---")
                        print(spleeter_result.stdout)
                        print("---" + " Spleeter STDERR ---")
                        print(spleeter_result.stderr)
                        print("---" + " End Spleeter Output ---")
                        # --- DEBUGGING OUTPUT END ---

                        if spleeter_result.returncode != 0:
                            print(f"Spleeter command failed with exit code {spleeter_result.returncode}.")
                            shutil.rmtree(output_dir, ignore_errors=True)
                            if args.link: break # If specific link failed, exit
                            else: continue # If playing from list, try next song
                        
                        # Spleeter outputs to a subdirectory named after the input file (without extension)
                        # We need to get the base name of the downloaded file
                        downloaded_filename_base = os.path.splitext(os.path.basename(temp_audio_file))[0]
                        spleeter_output_subdir = os.path.join(output_dir, downloaded_filename_base)
                        
                        # --- DEBUGGING OUTPUT START ---
                        print(f"Spleeter output directory: {output_dir}")
                        print(f"Expected Spleeter subdirectory: {spleeter_output_subdir}")
                        print("Contents of Spleeter output directory:")
                        if os.path.exists(output_dir):
                            ls_result = subprocess.run(["ls", "-R", output_dir], capture_output=True, text=True)
                            print(ls_result.stdout)
                        else:
                            print("Output directory does not exist.")
                        # --- DEBUGGING OUTPUT END ---

                        # Move vocals.wav to the main output_dir and clean up
                        if os.path.exists(spleeter_output_subdir) and os.path.exists(os.path.join(spleeter_output_subdir, "vocals.wav")):
                            shutil.move(os.path.join(spleeter_output_subdir, "vocals.wav"), vocals_file)
                            audio_to_play = vocals_file
                        else:
                            print("Vocals file not found after Spleeter processing.")
                            print(f"Looked for: {os.path.join(spleeter_output_subdir, 'vocals.wav')}")
                            shutil.rmtree(output_dir, ignore_errors=True)
                            if args.link: break # If specific link failed, exit
                            else: continue # If playing from list, try next song
                        
                        # Clean up other stems and the original downloaded audio
                        shutil.rmtree(spleeter_output_subdir, ignore_errors=True)
                        os.remove(temp_audio_file)

                print(f"\nPlaying: {audio_to_play}")
                
                process = subprocess.Popen(
                    ["mpv", "--no-video", audio_to_play],
                    stdin=subprocess.DEVNULL, # Detach mpv's stdin
                    start_new_session=True    # Run mpv in a new session/process group
                )

                time.sleep(1)

                action = input("Press Enter to skip, or type 'q' to quit: ")

                if process.poll() is None:
                    # Terminate the entire process group of mpv
                    os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                    time.sleep(0.1) # Give it a moment to terminate
                    if process.poll() is None: # If still running, force kill
                        os.killpg(os.getpgid(process.pid), signal.SIGKILL)

                if action.lower() == 'q':
                    print("Exiting player.")
                    break
                
                if args.link: # If a specific link was provided, exit after playing it once
                    break

        except KeyboardInterrupt:
            print("\nExiting player.")
            if process and process.poll() is None:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                time.sleep(0.1)
                if process.poll() is None:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        finally:
            # Ensure any running mpv process is killed on script exit
            if process and process.poll() is None:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                time.sleep(0.1)
                if process.poll() is None:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    
if __name__ == "__main__":
    main()