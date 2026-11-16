"""Convert a safetensors checkpoint to fp16 with bounded working memory."""
import json
import struct
import sys
from pathlib import Path
import numpy as np

source, target = map(Path, sys.argv[1:3])
with source.open('rb') as f:
    header_size = struct.unpack('<Q', f.read(8))[0]
    header = json.loads(f.read(header_size))
    source_data = 8 + header_size
    new_header, offset = {}, 0
    for name, info in header.items():
        if name == '__metadata__':
            new_header[name] = info
            continue
        start, end = info['data_offsets']
        size = (end-start)//2 if info['dtype'] == 'F32' else end-start
        new_header[name] = {'dtype': 'F16' if info['dtype'] == 'F32' else info['dtype'], 'shape': info['shape'], 'data_offsets': [offset, offset+size]}
        offset += size
    raw_header = json.dumps(new_header, separators=(',', ':')).encode('utf-8')
    raw_header += b' ' * (-len(raw_header) % 8)
    tmp = target.with_suffix(target.suffix + '.partial')
    with tmp.open('wb') as out:
        out.write(struct.pack('<Q', len(raw_header)))
        out.write(raw_header)
        for name, info in header.items():
            if name == '__metadata__':
                continue
            start, end = info['data_offsets']
            f.seek(source_data+start)
            remaining = end-start
            while remaining:
                block = f.read(min(remaining, 8*1024*1024))
                if not block:
                    raise EOFError(name)
                remaining -= len(block)
                if info['dtype'] == 'F32':
                    out.write(np.frombuffer(block, dtype='<f4').astype('<f2').tobytes())
                else:
                    out.write(block)
    tmp.replace(target)
print(target)
