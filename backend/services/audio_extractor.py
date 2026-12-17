import subprocess
from ..config import binary,maximum

def extract(video):
    audio=video.with_suffix('.mp3')
    subprocess.run([binary('ffmpeg'),'-nostdin','-protocol_whitelist','file','-i',video,'-t',str(maximum),'-vn','-ac','1','-ar','16000','-b:a','48k',audio],capture_output=True,timeout=300,check=True)
    return audio
