# PDF2Audiobook_Automation/src/navidrome_sender.py

import os
import paramiko
from dotenv import load_dotenv
from mutagen.id3 import ID3, TIT2, TPE1, TALB, APIC

# Load environment variables
load_dotenv()

class NavidromeSender:
    def __init__(self):
        self.host = os.getenv("SSH_HOST", "192.168.100.10")
        self.user = os.getenv("SSH_USER", "houssam")
        self.password = os.getenv("SSH_PASS")
        self.port = int(os.getenv("SSH_PORT", 22))
        
        # --- FIXED PATH ---
        # Matches your Docker volume: "/home/houssam/Audiobooks:/music/Audiobooks:ro"
        self.remote_base_dir = "/home/houssam/Audiobooks" 

    def tag_files(self, audio_dir: str, json_path: str):
        """
        Adds Title, Artist, and Cover Art to the MP3 file.
        """
        import json
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        book_title = data.get("book_title", "Unknown Title")
        cover_path = os.path.join(audio_dir, "cover.jpg")
        full_audio = os.path.join(audio_dir, "Full_Audiobook.mp3")
        
        if os.path.exists(full_audio):
            try:
                audio = ID3(full_audio)
            except:
                audio = ID3()

            audio.add(TIT2(encoding=3, text=book_title))
            audio.add(TPE1(encoding=3, text="AI Narrator"))
            audio.add(TALB(encoding=3, text=book_title))
            
            if os.path.exists(cover_path):
                with open(cover_path, 'rb') as albumart:
                    audio.add(APIC(
                        encoding=3,
                        mime='image/jpeg',
                        type=3, 
                        desc=u'Cover',
                        data=albumart.read()
                    ))

            audio.save(full_audio)
            print(f"🏷️  Tagged {os.path.basename(full_audio)} with metadata.")

    def upload_to_server(self, local_folder: str):
        """
        Uploads ONLY the Full Audiobook and Cover to the server.
        """
        folder_name = os.path.basename(local_folder.rstrip(os.sep))
        remote_path = f"{self.remote_base_dir}/{folder_name}"

        print(f"🚀 Connecting to {self.host}...")
        
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            ssh.connect(self.host, port=self.port, username=self.user, password=self.password)
            sftp = ssh.open_sftp()

            # Create remote directory
            print(f"📂 Creating remote directory: {remote_path}")
            self._recursive_mkdir(sftp, remote_path)

            # Upload files
            files = os.listdir(local_folder)
            for file in files:
                local_file = os.path.join(local_folder, file)
                remote_file = f"{remote_path}/{file}"

                # --- FILTER: Only Full Audio + Cover ---
                if file == "Full_Audiobook.mp3" or file == "cover.jpg":
                    print(f"📤 Uploading {file}...")
                    sftp.put(local_file, remote_file)
                # ---------------------------------------

            sftp.close()
            ssh.close()
            print("✅ Upload Complete!")
        
        except Exception as e:
            print(f"❌ Upload Error: {e}")
            raise e

    def _recursive_mkdir(self, sftp, remote_directory):
        """
        Recursively creates directories on the remote server.
        """
        dirs_ = []
        while len(remote_directory) > 1:
            dirs_.append(remote_directory)
            remote_directory, _ = os.path.split(remote_directory)

        while len(dirs_):
            dir_ = dirs_.pop()
            try:
                sftp.stat(dir_)
            except IOError:
                try:
                    sftp.mkdir(dir_)
                except IOError:
                    pass