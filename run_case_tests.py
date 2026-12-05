"""Rekam hasil aktual enam skenario langsung dari endpoint Flask.

Perintah: python run_case_tests.py
Keluaran: rekap_hasil_aktual.csv dan jejak_u02_aktual.json
"""
import csv
import json
from pathlib import Path
from app import app

CASES = [
    ('U01', 'Trips jalur utama', ['G01','G02','G03'], ['R01'], 'P01','U01_Trips.png'),
    ('U02', 'Antraknosa dan fakta F01', ['G04','G05','G06','G07'], ['R02','R03','R04'], 'P02','U02_Antraknosa.png'),
    ('U03', 'Layu bakteri', ['G08','G09','G10','G11'], ['R05','R06','R09'], 'P03','U03_Layu_Bakteri.png'),
    ('U04', 'Virus kuning tanpa G02', ['G12','G13','G14','G15'], [], None,'U04_Virus_Kuning_Tanpa_G02.png'),
    ('U05', 'Jawaban kosong', [], None, 'HTTP 400','U05_Input_Kosong.png'),
    ('U06', 'G01 saja', ['G01'], [], None,'U06_Tanpa_Aturan.png'),
]
BASE=Path(__file__).resolve().parent


def main():
    fieldnames=['ID dan tujuan','Masukan gejala Ya','Aturan diharapkan','Hasil diharapkan',
                'Hasil aktual program','Status','Bukti screenshot']
    rows=[]
    with app.test_client() as client:
        for id_, purpose, yes, expected_rules, expected_p, screenshot in CASES:
            answers={} if id_=='U05' else {f'G{i:02d}':'yes' if f'G{i:02d}' in yes else 'no' for i in range(1,16)}
            response=client.post('/api/consult',json={'answers':answers})
            body=response.get_json()
            if id_=='U05':
                matched=response.status_code==400 and body.get('status')=='error'
            else:
                actual_p={item['id'] for item in body.get('identified_disorders',[])}
                expected_p_set={expected_p} if expected_p else set()
                matched=(response.status_code==200 and actual_p==expected_p_set
                         and set(body.get('fired_rules',[]))==set(expected_rules))
            disorders=', '.join(d['id']+' '+d['name'] for d in body.get('identified_disorders',[])) or 'Belum teridentifikasi'
            rules=', '.join(body.get('fired_rules',[])) or 'Tidak ada'
            intermediate=', '.join(f['id'] for f in body.get('intermediate_facts',[])) or 'Tidak ada'
            actual=(f'HTTP {response.status_code}: '+body.get('message','') if response.status_code!=200
                    else f'{disorders}; aturan: {rules}; fakta antara: {intermediate}; {body.get("message", "")}')
            rows.append({
                fieldnames[0]:f'{id_}: {purpose}',fieldnames[1]:', '.join(yes) or '(kosong)',
                fieldnames[2]:', '.join(expected_rules) if expected_rules is not None else 'Tidak dieksekusi',
                fieldnames[3]:expected_p or ('HTTP 400' if id_=='U05' else 'Belum teridentifikasi'),
                fieldnames[4]:actual,fieldnames[5]:'Sesuai' if matched else 'Tidak sesuai',
                fieldnames[6]:f'Buat screenshot manual: {screenshot}'
            })
            print(f'{id_} | {"Sesuai" if matched else "Tidak sesuai"} | {actual}')
            if id_=='U02':
                (BASE/'jejak_u02_aktual.json').write_text(json.dumps(body,indent=2,ensure_ascii=False),encoding='utf-8')
    with (BASE/'rekap_hasil_aktual.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=fieldnames,delimiter=';')
        writer.writeheader();writer.writerows(rows)
    print('\nRekap dari respons nyata tersimpan: rekap_hasil_aktual.csv')
    print('Jejak U02 tersimpan: jejak_u02_aktual.json')
    print('Screenshot U01–U06 tetap harus diambil manual dari halaman web.')


if __name__=='__main__':
    main()
