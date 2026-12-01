"""Gera o QR code do site. Uso: python -m scripts.gerar_qrcode https://seu-endereco"""
import sys

import segno

if len(sys.argv) != 2 or not sys.argv[1].startswith('https://'):
    sys.exit('Uso: python -m scripts.gerar_qrcode https://seu-endereco')
qr = segno.make(sys.argv[1], error='q', micro=False)
qr.save('qrcode-guia-ifs.png', scale=20, border=4)
qr.save('qrcode-guia-ifs.svg', scale=10, border=4)
print('Criados: qrcode-guia-ifs.png e qrcode-guia-ifs.svg ->', sys.argv[1])
