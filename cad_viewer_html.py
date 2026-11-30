# cad_viewer_html.py — DZ-RetroFit v20.1 — CAD Viewer HTML Generator

def generate_cad_viewer_html(stl_url: str, width: str = "100%", height: str = "500px") -> str:
    html = f"""
    <div style="width:{width};height:{height};border-radius:12px;overflow:hidden;border:1px solid #21262D;">
        <iframe src="https://3dviewer.net/embed.html#model={stl_url}&camera=0,0,0,0,0,1,1&bgcolor=10,12,16"
                style="width:100%;height:100%;border:none;" allowfullscreen>
        </iframe>
    </div>
    <p style="color:#8B949E;font-size:0.8rem;text-align:center;margin-top:8px;">
        🖱️ استخدم الفأرة للتدوير | 📜 التكبير/التصغير بالعجلة | 🖐️ السحب للتحريك
    </p>
    """
    return html
