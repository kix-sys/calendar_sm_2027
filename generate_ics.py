import fitz
import re
from datetime import datetime, timedelta

doc = fitz.open("calendar_sm_2027.pdf")

# Halaman PDF yang berisi kalender bulanan (index halaman dimulai dari 0)
month_pages = {
    1: 6, 2: 8, 3: 10, 4: 12, 5: 14, 6: 16,
    7: 18, 8: 20, 9: 22, 10: 24, 11: 26, 12: 28
}

def escape_ics(text):
    # Format escape karakter khusus agar terbaca rapi di Apple Calendar
    return (text.replace("\\", "\\\\")
                .replace(";", "\\;")
                .replace(",", "\\,")
                .replace("\n", "\\n"))

ics_lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Kalender Keberuntungan 2027//ID",
    "X-WR-CALNAME:Kalender Keberuntungan 2027",
    "X-WR-TIMEZONE:Asia/Jakarta"
]

for month, page_idx in month_pages.items():
    page = doc[page_idx]
    blocks = page.get_text("dict")["blocks"]
    drawings = page.get_drawings()

    # 1. Kumpulkan koordinat semua angka tanggal (01-31) di halaman bulan tersebut
    dates_pos = []
    for b in blocks:
        if "lines" not in b:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                txt = s["text"].strip()
                if re.match(r"^(0[1-9]|[12][0-9]|3[01])$", txt) and s["size"] > 14:
                    day_num = int(txt)
                    x0, y0, x1, y1 = s["bbox"]
                    # Abaikan sisa tanggal bulan sebelumnya di baris paling atas (misal tgl 30/31)
                    if day_num > 20 and y0 < 350:
                        continue
                    dates_pos.append({"day": day_num, "x": x0, "y": y0})

    # Tentukan batas kolom X (7 hari) dan baris Y untuk memetakan kotak setiap tanggal
    col_xs = sorted(list(set(round(d["x"], -1) for d in dates_pos)))
    row_ys = sorted(list(set(round(d["y"], -1) for d in dates_pos)))

    for d_info in dates_pos:
        day_num = d_info["day"]
        dx, dy = d_info["x"], d_info["y"]

        # Tentukan batas kotak (bounding box) sel tanggal saat ini
        next_xs = [x for x in col_xs if x > dx + 20]
        max_x = next_xs[0] - 5 if next_xs else page.rect.width

        next_ys = [y for y in row_ys if y > dy + 20]
        max_y = next_ys[0] - 5 if next_ys else page.rect.height - 40

        # 2. Deteksi titik warna indikator kategori di kanan atas kotak tanggal
        category = "🟢 Ordinary Day"
        for dr in drawings:
            rect = dr["rect"]
            if (dy - 10) <= rect.y0 <= (dy + 25) and (dx + 30) <= rect.x0 <= max_x and rect.width < 15:
                fill = dr.get("fill")
                if fill:
                    r, g, b = [int(c * 255) for c in fill]
                    if r > 180 and g < 80:
                        category = "🔴 Lucky Day"
                    elif g > 120 and r < 100:
                        category = "🟢 Ordinary Day"
                    elif r < 80 and g < 80 and b < 80:
                        category = "⚫ Unlucky Day"
                    break

        # 3. Ekstrak teks Favorable (Merah) dan Unfavorable (Hitam) di dalam kotak sel tanggal
        favorable_parts = []
        unfavorable_parts = []

        for b in blocks:
            if "lines" not in b:
                continue
            for l in b["lines"]:
                for s in l["spans"]:
                    sx0, sy0, sx1, sy1 = s["bbox"]
                    # Filter teks yang berada di dalam kotak tanggal (di bawah angka tanggal)
                    if (dx - 5) <= sx0 <= max_x and (dy + 15) <= sy0 <= max_y:
                        txt = s["text"].strip()
                        if not txt:
                            continue
                        color = s["color"]
                        r = (color >> 16) & 255
                        g = (color >> 8) & 255
                        b_col = color & 255

                        if r > 180 and g < 80 and b_col < 80:
                            favorable_parts.append(txt)
                        elif r < 80 and g < 80 and b_col < 80:
                            unfavorable_parts.append(txt)

        fav_text = " ".join(favorable_parts).replace(" ,", ",").strip()
        unfav_text = " ".join(unfavorable_parts).replace(" ,", ",").strip()

        # Susun isi catatan (Description)
        desc_lines = [f"Kategori: {category}"]
        if fav_text:
            desc_lines.append(f"\n✅ Favorable Activities:\n{fav_text}")
        if unfav_text:
            desc_lines.append(f"\n❌ Unfavorable Activities:\n{unfav_text}")

        description = escape_ics("\n".join(desc_lines))

        tgl_awal = datetime(2027, month, day_num)
        tgl_akhir = tgl_awal + timedelta(days=1)

        ics_lines.extend([
            "BEGIN:VEVENT",
            f"UID:2027{month:02d}{day_num:02d}-keberuntungan@github",
            f"DTSTART;VALUE=DATE:{tgl_awal.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{tgl_akhir.strftime('%Y%m%d')}",
            f"SUMMARY:{category}",
            f"DESCRIPTION:{description}",
            "END:VEVENT"
        ])

ics_lines.append("END:VCALENDAR")

with open("kalender_2027.ics", "w", encoding="utf-8") as f:
    f.write("\n".join(ics_lines))
