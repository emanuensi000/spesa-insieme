"""PDF da immagini JPEG originali, senza dipendenze esterne."""
import struct


def image_pdf(pages):
    """PDF locale con le immagini originali, senza ricompressione né dipendenze."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    for path in pages:
        data = path.read_bytes()
        if data[:2] != b'\xff\xd8':
            raise ValueError(f"Immagine JPEG non valida: {path}")
        offset = 2
        while offset + 9 < len(data):
            marker = data[offset:offset + 2]
            length = struct.unpack('>H', data[offset + 2:offset + 4])[0]
            if marker in [b'\xff\xc0', b'\xff\xc1', b'\xff\xc2']:
                height, width = struct.unpack('>HH', data[offset + 5:offset + 9])
                break
            if length < 2:
                raise ValueError('Segmento JPEG non valido')
            offset += 2 + length
        else:
            raise ValueError("Dimensioni JPEG mancanti")
        index = len(objects) + 1
        kids.append(f"{index} 0 R")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Resources << /XObject << /Im {index+1} 0 R >> >> /Contents {index+2} 0 R >>".encode())
        objects.append(f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(data)} >>\nstream\n".encode() + data + b"\nendstream")
        content = f"q {width} 0 0 {height} 0 0 cm /Im Do Q".encode()
        objects.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    pdf = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return pdf

