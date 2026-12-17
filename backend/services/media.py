"""Linux/serverless media processing via bundled FFmpeg libraries."""
import av
from ..config import maximum, cfg


def probe(path):
    with path.open('rb') as f:
        header=f.read(4096)
    if header[4:8]==b'ftyp':
        fmt='mov'
    elif header.startswith(bytes.fromhex('1a45dfa3')) and b'webm' in header:
        fmt='matroska'
    else:
        raise ValueError('Поддерживаются MP4 и WebM')
    with av.open(str(path),format=fmt,options={'protocol_whitelist':'file'}) as src:
        if not src.streams.video or not src.streams.audio:
            raise ValueError('Нужна видеозапись со звуком.')
        duration=(src.duration or 0)/av.time_base
        if not duration:
            for packet in src.demux():
                if packet.pts is not None:
                    duration=max(duration,float((packet.pts+(packet.duration or 0))*packet.time_base))
                    if duration>maximum: break
        if not int(cfg['MIN_VIDEO_DURATION_SEC'])<=duration<=maximum:
            raise ValueError(f'Проверьте длительность записи. Максимум {maximum} секунд.')
        return duration


def extract(path):
    audio=path.with_suffix('.mp3')
    with av.open(str(path),options={'protocol_whitelist':'file'}) as src, av.open(str(audio),'w') as dst:
        out=dst.add_stream('libmp3lame',rate=16000)
        out.layout='mono'
        out.bit_rate=48000
        length=0
        for frame in src.decode(audio=0):
            length+=frame.samples/frame.sample_rate
            if length>maximum+1:
                raise ValueError('Слишком длинная аудиодорожка.')
            frame.pts=None
            dst.mux(out.encode(frame))
        dst.mux(out.encode(None))
    return audio
