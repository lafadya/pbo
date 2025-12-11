from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import timedelta
from sqlalchemy import func

# --- INISIASI FLASK DAN KONFIGURASI ---
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///playlist_db.sqlite3'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'kunci_rahasia_musicku' 
app.config['DEBUG'] = True 

db = SQLAlchemy(app)

# --- MODEL DATA ---

# Tabel perantara Many-to-Many
playlist_songs = db.Table('playlist_songs',
    db.Column('playlist_id', db.Integer, db.ForeignKey('playlist.id'), primary_key=True),
    db.Column('lagu_id', db.Integer, db.ForeignKey('lagu_pop.id'), primary_key=True)
)

class LaguPop(db.Model):
    __tablename__ = 'lagu_pop' 
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(200), nullable=False)
    penyanyi = db.Column(db.String(100), nullable=False)
    durasi_detik = db.Column(db.Integer, default=180)
    # Kolom Cover URL
    cover_url = db.Column(db.String(255), default='/static/images/default.png') 
    # KOLOM BARU UNTUK PATH FILE AUDIO (PENTING)
    audio_path = db.Column(db.String(255), nullable=True) 

    @property
    def durasi(self):
        total_seconds = self.durasi_detik
        minutes, seconds = divmod(total_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours > 0:
             return f"{hours:02}:{minutes:02}:{seconds:02}"
        return f"{minutes:02}:{seconds:02}"

class Playlist(db.Model):
    __tablename__ = 'playlist'
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    daftar_lagu = db.relationship('LaguPop', secondary=playlist_songs, lazy='subquery',
        backref=db.backref('playlists', lazy=True))
    
    @property
    def jumlah_lagu(self):
        return len(self.daftar_lagu)

class PlayerStatus(db.Model):
    __tablename__ = 'player_status'
    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(5), default='STOP')
    lagu_saat_ini_id = db.Column(db.Integer, db.ForeignKey('lagu_pop.id'), nullable=True)
    lagu_saat_ini = db.relationship('LaguPop') 
    
# --- INSIASI DB & Data Dummy ---
with app.app_context():
    db.create_all()

    # Data Dummy Lagu (5 LAGU UNIK)
    if LaguPop.query.count() < 5: 
        
        # 1. Pop/Remix (Aisiteru)
        lagu1 = LaguPop(judul="Aisiteru 2 (Remix)", penyanyi="Maman Fvndy", durasi_detik=220, 
                        cover_url="/static/images/aisiteru_cover.png", 
                        audio_path="lagu_aisiteru.mp3") 
        
        # 2. Dangdut Pop (Ropang)
        lagu4 = LaguPop(judul="Ropang", penyanyi="Denny Caknan", durasi_detik=260, 
                        cover_url="/static/images/ropang_cover.jpg",
                        audio_path="lagu_ropang.mp3") 
        
        # 3. Pop (Menuju Senja)
        lagu5 = LaguPop(judul="Menuju Senja", penyanyi="Payung Teduh", durasi_detik=306, 
                        cover_url="/static/images/payung_teduh_cover.jpg",
                        audio_path="lagu_payung_teduh.mp3")
        
        # 4. Dangdut (Tamu Undangan)
        lagu6 = LaguPop(judul="Tamu Undangan", penyanyi="Ajeng Febria", durasi_detik=245, 
                        cover_url="/static/images/tamu_undangan_cover.jpg",
                        audio_path="lagu_tamu_undangan.mp3") 
                        
        # 5. Jazz (Midnight Bossa Nova)
        lagu7 = LaguPop(judul="Midnight Bossa Nova", penyanyi="Jazz All Stars", durasi_detik=280, 
                        cover_url="/static/images/jazz_cover.jpg",
                        audio_path="lagu_jazz.mp3") 
        

        # HANYA menambahkan 5 lagu unik ini
        db.session.add_all([lagu1, lagu4, lagu5, lagu6, lagu7])
        db.session.commit()
    
    # Data Dummy Playlist
    if Playlist.query.count() == 0:
        p1 = Playlist(nama="Chill Vibe")
        if LaguPop.query.first(): p1.daftar_lagu.append(LaguPop.query.first())
        db.session.add(p1)
        db.session.commit()

    # Memastikan PlayerStatus Aman
    if not PlayerStatus.query.get(1):
        first_song = LaguPop.query.first() 
        player = PlayerStatus(id=1, status='STOP', lagu_saat_ini=first_song)
        db.session.add(player)
        db.session.commit()
    elif PlayerStatus.query.get(1) and not PlayerStatus.query.get(1).lagu_saat_ini_id:
        PlayerStatus.query.get(1).lagu_saat_ini = LaguPop.query.first()
        db.session.commit()
        
# --- FUNGSI KONTROL NAVIGASI LAGU (Ditempatkan sebelum ROUTES yang memanggilnya) ---

def get_next_previous_song(current_lagu_id, action):
    """Mencari lagu berikutnya atau sebelumnya berdasarkan ID urutan."""
    # Ambil semua lagu diurutkan berdasarkan ID (asumsi ini adalah urutan playlist umum)
    all_songs = LaguPop.query.order_by(LaguPop.id.asc()).all()
    if not all_songs:
        return None
        
    all_ids = [s.id for s in all_songs]
    
    # Mencari indeks lagu saat ini dalam list ID
    try:
        current_index = all_ids.index(current_lagu_id)
    except ValueError:
        return all_songs[0] # Jika lagu saat ini tidak ditemukan, kembali ke lagu pertama

    if action == 'NEXT':
        next_index = (current_index + 1) % len(all_ids) # Loop kembali ke awal
        return all_songs[next_index]
    
    elif action == 'PREVIOUS':
        previous_index = (current_index - 1 + len(all_ids)) % len(all_ids) # Loop kembali ke akhir
        return all_songs[previous_index]
    
    return all_songs[current_index] # Default

@app.route('/player/next/<user_type>')
def next_song(user_type):
    player = PlayerStatus.query.get(1)
    
    if player.lagu_saat_ini_id:
        next_lagu = get_next_previous_song(player.lagu_saat_ini_id, 'NEXT')
        
        if next_lagu:
            player.lagu_saat_ini = next_lagu
            player.status = 'PLAY' # Otomatis putar lagu berikutnya
            db.session.commit()
    
    # Redirect kembali ke halaman detail jika asalnya dari halaman detail
    referer = request.headers.get('Referer')
    if referer and 'detail' in referer and player.lagu_saat_ini_id:
        return redirect(url_for('detail_lagu', lagu_id=player.lagu_saat_ini_id, user_type=user_type))
    return redirect(url_for('daftar_lagu', user_type=user_type))


@app.route('/player/previous/<user_type>')
def previous_song(user_type):
    player = PlayerStatus.query.get(1)
    
    if player.lagu_saat_ini_id:
        prev_lagu = get_next_previous_song(player.lagu_saat_ini_id, 'PREVIOUS')
        
        if prev_lagu:
            player.lagu_saat_ini = prev_lagu
            player.status = 'PLAY'
            db.session.commit()
    
    # Redirect kembali ke halaman detail jika asalnya dari halaman detail
    referer = request.headers.get('Referer')
    if referer and 'detail' in referer and player.lagu_saat_ini_id:
        return redirect(url_for('detail_lagu', lagu_id=player.lagu_saat_ini_id, user_type=user_type))
    return redirect(url_for('daftar_lagu', user_type=user_type))
    
# --- VIEWS/ROUTES ---

@app.route('/')
def index():
    return redirect(url_for('login')) 

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user_type = request.form.get('user_type', 'user') 
        if request.form['username'] and request.form['password']:
            return redirect(url_for('daftar_lagu', user_type=user_type))
        return render_template('login.html', error="Mohon isi data lengkap.")
    return render_template('login.html') 

@app.route('/upgrade')
def upgrade_premium():
    user_type = request.args.get('user_type', 'user')
    return render_template('upgrade.html', user_type=user_type) 

@app.route('/payment')
def payment():
    return render_template('payment.html')

# 1. DASHBOARD LAGU (CRUD: READ & List)
@app.route('/home') 
def daftar_lagu():
    user_type = request.args.get('user_type', 'user') 
    error_message = request.args.get('error', None) 
    
    semua_lagu = LaguPop.query.order_by(LaguPop.id.desc()).all()
    semua_playlist = Playlist.query.all()
    player = PlayerStatus.query.get(1) 
    
    recent_release = semua_lagu[0] if semua_lagu else None
    
    # Kueri untuk Mix dan Playlist Populer (Ropang dan Tamu Undangan)
    lagu_ropang = LaguPop.query.filter_by(judul="Ropang").first()
    lagu_tamu_undangan = LaguPop.query.filter_by(judul="Tamu Undangan").first()
    
    playlists_mix = [] 
    if lagu_ropang:
        playlists_mix.append(lagu_ropang)
    if lagu_tamu_undangan:
        playlists_mix.append(lagu_tamu_undangan)


    return render_template('daftar_lagu.html', 
                            semua_lagu=semua_lagu, 
                            player=player,
                            lagu_player=player.lagu_saat_ini,
                            recent_release=recent_release,
                            playlists_mix=playlists_mix, 
                            semua_playlist=semua_playlist,
                            error=error_message, 
                            user_type=user_type 
                          )

# 2. CRUD LAGU: CREATE (Menambah Lagu)
@app.route('/lagu/tambah', methods=['GET', 'POST'])
def tambah_lagu():
    user_type = request.args.get('user_type', 'user')
    
    if request.method == 'POST':
        durasi_str = request.form['durasi']
        try:
            parts = list(map(int, durasi_str.split(':')))
            if len(parts) == 3: durasi_detik = parts[0] * 3600 + parts[1] * 60 + parts[2]
            elif len(parts) == 2: durasi_detik = parts[0] * 60 + parts[1]
            else: raise ValueError("Format tidak valid")
        except:
            return render_template('tambah.html', error="Format durasi tidak valid.", user_type=user_type)

        lagu_baru = LaguPop(
            judul=request.form['judul'], 
            penyanyi=request.form['penyanyi'], 
            durasi_detik=durasi_detik, 
            cover_url=request.form.get('cover_url', '/static/images/default.png'),
            audio_path=request.form.get('audio_path', None) # Ambil path audio dari form
        )
        db.session.add(lagu_baru)
        db.session.commit()
        return redirect(url_for('daftar_lagu', user_type=user_type))
    
    return render_template('tambah.html', user_type=user_type)

# 3. CRUD LAGU: DELETE (Menghapus Lagu)
@app.route('/lagu/hapus/<int:lagu_id>/<user_type>', methods=['POST'])
def hapus_lagu(lagu_id, user_type):
    lagu = LaguPop.query.get_or_404(lagu_id)
    
    for p in lagu.playlists:
        p.daftar_lagu.remove(lagu)
    
    player = PlayerStatus.query.get(1)
    if player.lagu_saat_ini_id == lagu_id:
        player.lagu_saat_ini = LaguPop.query.order_by(LaguPop.id).first()
        player.status = 'STOP'

    db.session.delete(lagu)
    db.session.commit()
    return redirect(url_for('daftar_lagu', user_type=user_type))


# 4. CRUD LAGU: READ (Search)
@app.route('/cari')
def cari_lagu():
    query = request.args.get('q', '') 
    user_type = request.args.get('user_type', 'user')
    
    list_hasil = []
    if query:
        list_hasil = LaguPop.query.filter(
            (LaguPop.judul.ilike(f'%{query}%')) | 
            (LaguPop.penyanyi.ilike(f'%{query}%'))
        ).order_by(LaguPop.judul).all()

    player = PlayerStatus.query.get(1)
    semua_playlist = Playlist.query.all()

    return render_template('cari.html', 
                            query=query, 
                            list_hasil=list_hasil, 
                            jumlah_hasil=len(list_hasil),
                            player=player,
                            lagu_player=player.lagu_saat_ini,
                            semua_playlist=semua_playlist,
                            user_type=user_type)


# 5. DETAIL LAGU (Tampilan Membesar/Player View)
@app.route('/lagu/<int:lagu_id>/detail/<user_type>')
def detail_lagu(lagu_id, user_type):
    lagu = LaguPop.query.get_or_404(lagu_id)
    player = PlayerStatus.query.get(1)
    
    lagu_terkait = LaguPop.query.filter(LaguPop.penyanyi == lagu.penyanyi, LaguPop.id != lagu_id).limit(5).all()
    semua_playlist = Playlist.query.all()

    return render_template('player_view.html',
                            lagu=lagu,
                            lagu_terkait=lagu_terkait,
                            player=player,
                            lagu_player=player.lagu_saat_ini,
                            semua_playlist=semua_playlist,
                            user_type=user_type)


# 6. PLAYER CONTROLS (CRUD: Update Player Status)
@app.route('/player/putar/<int:lagu_id>/<user_type>')
def putar_lagu(lagu_id, user_type):
    # AKUN FREE BOLEH PUTAR LAGU
    lagu = LaguPop.query.get_or_404(lagu_id)
    player = PlayerStatus.query.get(1)
    player.status = 'PLAY'
    player.lagu_saat_ini = lagu
    db.session.commit()
    return redirect(url_for('daftar_lagu', user_type=user_type))

@app.route('/player/kontrol/<aksi>/<user_type>')
def kontrol_player(aksi, user_type):
    # Kontrol Play/Pause/Stop diizinkan
    player = PlayerStatus.query.get(1)
    if aksi in ['PLAY', 'PAUSE', 'STOP']:
        player.status = aksi
        db.session.commit()
    return redirect(url_for('daftar_lagu', user_type=user_type))

# --- FUNGSI KONTROL PLAYER VIEW FULL-SCREEN ---
@app.route('/player/kontrol_view/<int:lagu_id>/<aksi>/<user_type>')
def kontrol_player_view(lagu_id, aksi, user_type):
    # AKUN FREE BOLEH PUTAR LAGU
    
    player = PlayerStatus.query.get(1)
    lagu = LaguPop.query.get_or_404(lagu_id)
    
    if aksi in ['PLAY', 'PAUSE']:
        if player.lagu_saat_ini_id != lagu_id:
             player.lagu_saat_ini = lagu
             player.status = 'PLAY'
        elif aksi == 'PLAY' and player.status != 'PLAY':
            player.status = 'PLAY'
        elif aksi == 'PAUSE' and player.status == 'PLAY':
            player.status = 'PAUSE'
        
        db.session.commit()
    
    return redirect(url_for('detail_lagu', lagu_id=lagu_id, user_type=user_type))


# 7. CRUD PLAYLIST: CREATE/READ/DELETE
@app.route('/playlist/tambah', methods=['POST'])
def tambah_playlist():
    nama_playlist = request.form.get('nama_playlist')
    user_type = request.form.get('user_type', 'user')
    if nama_playlist:
        playlist_baru = Playlist(nama=nama_playlist)
        db.session.add(playlist_baru)
        db.session.commit()
    return redirect(url_for('daftar_lagu', user_type=user_type))

@app.route('/playlist/<int:playlist_id>/<user_type>')
def detail_playlist(playlist_id, user_type):
    playlist = Playlist.query.get_or_404(playlist_id)
    player = PlayerStatus.query.get(1) 
    
    return render_template('detail_playlist.html',
                            playlist=playlist,
                            lagu_player=player.lagu_saat_ini,
                            player=player,
                            user_type=user_type)

@app.route('/playlist/hapus/<int:playlist_id>/<user_type>', methods=['POST'])
def hapus_playlist(playlist_id, user_type):
    playlist = Playlist.query.get_or_404(playlist_id)
    db.session.delete(playlist)
    db.session.commit()
    return redirect(url_for('daftar_lagu', user_type=user_type))

# 8. CRUD PLAYLIST: ADD SONG TO PLAYLIST
@app.route('/playlist/add_song/<int:lagu_id>/<int:playlist_id>/<user_type>', methods=['POST'])
def add_song_to_playlist(lagu_id, playlist_id, user_type):
    lagu = LaguPop.query.get_or_404(lagu_id)
    playlist = Playlist.query.get_or_404(playlist_id)
    
    # Cek apakah lagu sudah ada di playlist
    if lagu not in playlist.daftar_lagu:
        playlist.daftar_lagu.append(lagu)
        db.session.commit()
    
    return redirect(url_for('daftar_lagu', user_type=user_type))

# --- RUN APLIKASI ---
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)