import subprocess,json,math
from ..config import binary,cfg,maximum

def probe(path):
    try:
        data=json.loads(subprocess.check_output([binary('ffprobe'),'-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm','-show_streams','-show_format','-of','json',path],stderr=subprocess.DEVNULL,timeout=45))
    except Exception:
        raise ValueError('Не удалось прочитать MP4 или WebM')
    with open(path,'rb') as f:
        header=f.read(4096)
    fmt=data['format']['format_name']
    if not ('mp4' in fmt and header[4:8]==b'ftyp' or 'webm' in fmt and b'webm' in header):
        raise ValueError('Поддерживаются MP4 и WebM')
    types={s['codec_type'] for s in data['streams']}
    if 'video' not in types: raise ValueError('Нет видео')
    if 'audio' not in types: raise ValueError('Нет аудиодорожки')
    duration=float(data['format'].get('duration') or 0)
    if not duration:
        result=subprocess.run([binary('ffmpeg'),'-protocol_whitelist','file','-i',path,'-t',str(maximum+1),'-map','0','-c','copy','-progress','pipe:1','-f','null','-'],capture_output=True,timeout=120)
        duration=max([int(x[12:])/1e6 for x in result.stdout.splitlines() if x.startswith(b'out_time_us=') and x[12:].isdigit()] or [0])
    if not math.isfinite(duration) or not int(cfg['MIN_VIDEO_DURATION_SEC'])<=duration<=maximum:
        raise ValueError(f'Допустимая длительность от {cfg["MIN_VIDEO_DURATION_SEC"]} до {maximum} сек.')
    return duration
