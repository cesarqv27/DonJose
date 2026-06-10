from flask import Flask, render_template, request, redirect, url_for, session, flash
from functools import wraps
import sqlite3, hashlib, os, base64

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'clave-super-secreta-2024')
DB = 'database.db'
UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXT

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                rol TEXT DEFAULT 'admin'
            );
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                precio REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                imagen TEXT,
                creado TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS servicios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                precio REAL NOT NULL,
                duracion TEXT,
                imagen TEXT,
                creado TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                email TEXT,
                telefono TEXT,
                direccion TEXT,
                foto TEXT,
                creado TEXT DEFAULT (datetime('now'))
            );
        ''')
        # Migración: agregar columna imagen si no existe
        for tabla, col in [('productos','imagen'),('servicios','imagen'),('clientes','foto')]:
            try:
                conn.execute(f'ALTER TABLE {tabla} ADD COLUMN {col} TEXT')
            except:
                pass
        admin_pw = hashlib.sha256('admin123'.encode()).hexdigest()
        conn.execute('INSERT OR IGNORE INTO usuarios (nombre,email,password,rol) VALUES (?,?,?,?)',
            ('Administrador','admin@demo.com', admin_pw,'admin'))

def hash_pw(pw): return hashlib.sha256(pw.encode()).hexdigest()

def save_image(file, prefix='img'):
    if file and file.filename and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        import uuid
        filename = f"{prefix}_{uuid.uuid4().hex[:8]}.{ext}"
        path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(path)
        return filename
    return None

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ── AUTH ──
@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user_id' in session else url_for('login'))

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pw = hash_pw(request.form['password'])
        with get_db() as conn:
            user = conn.execute('SELECT * FROM usuarios WHERE email=? AND password=?',(email,pw)).fetchone()
        if user:
            session['user_id'] = user['id']
            session['user_nombre'] = user['nombre']
            return redirect(url_for('dashboard'))
        flash('Correo o contraseña incorrectos','error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ── DASHBOARD ──
@app.route('/dashboard')
@login_required
def dashboard():
    with get_db() as conn:
        stats = {
            'productos': conn.execute('SELECT COUNT(*) FROM productos').fetchone()[0],
            'servicios': conn.execute('SELECT COUNT(*) FROM servicios').fetchone()[0],
            'clientes':  conn.execute('SELECT COUNT(*) FROM clientes').fetchone()[0],
            'usuarios':  conn.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0],
        }
        ultimos_productos = conn.execute('SELECT * FROM productos ORDER BY id DESC LIMIT 4').fetchall()
    return render_template('dashboard.html', stats=stats, ultimos_productos=ultimos_productos)

# ── CRUD USUARIOS ──
@app.route('/usuarios')
@login_required
def usuarios():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM usuarios ORDER BY id DESC').fetchall()
    return render_template('tabla.html', titulo='Usuarios', items=rows,
        columnas=['ID','Nombre','Correo','Rol'],
        campos_key=['id','nombre','email','rol'],
        crear_url=url_for('usuario_crear'), entidad='usuario', con_imagen=False)

@app.route('/usuarios/crear', methods=['GET','POST'])
@login_required
def usuario_crear():
    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password'].strip()
        rol = request.form['rol']

        if not password:
            flash('La contraseña es obligatoria para crear un usuario', 'error')
            return render_template('form.html', titulo='Nuevo Usuario', entidad='usuario',
                campos=usuario_campos(), accion=url_for('usuario_crear'),
                item=request.form, con_imagen=False)

        try:
            with get_db() as conn:
                conn.execute(
                    'INSERT INTO usuarios (nombre,email,password,rol) VALUES (?,?,?,?)',
                    (nombre, email, hash_pw(password), rol)
                )
            flash('Usuario creado', 'success')
            return redirect(url_for('usuarios'))

        except sqlite3.IntegrityError:
           flash('Ese correo ya está registrado. Usa otro correo.', 'error')
           return render_template('form.html', titulo='Nuevo Usuario', entidad='usuario',
           campos=usuario_campos(), accion=url_for('usuario_crear'),
            item=request.form, con_imagen=False)

    return render_template('form.html', titulo='Nuevo Usuario', entidad='usuario',
        campos=usuario_campos(), accion=url_for('usuario_crear'), item=None, con_imagen=False)

@app.route('/usuarios/editar/<int:id>', methods=['GET','POST'])
@login_required
def usuario_editar(id):
    with get_db() as conn:
        item = conn.execute('SELECT * FROM usuarios WHERE id=?', (id,)).fetchone()

    if not item:
        flash('Usuario no encontrado', 'error')
        return redirect(url_for('usuarios'))

    if request.method == 'POST':
        nombre = request.form['nombre'].strip()
        email = request.form['email'].strip().lower()
        rol = request.form['rol']
        password = request.form.get('password', '').strip()

        try:
            with get_db() as conn:
                conn.execute(
                    'UPDATE usuarios SET nombre=?, email=?, rol=? WHERE id=?',
                    (nombre, email, rol, id)
                )

                if password:
                    conn.execute(
                        'UPDATE usuarios SET password=? WHERE id=?',
                        (hash_pw(password), id)
                    )

            flash('Usuario actualizado', 'success')
            return redirect(url_for('usuarios'))

        except sqlite3.IntegrityError:
            flash('Ese correo ya está registrado por otro usuario.', 'error')
            return render_template('form.html', titulo='Editar Usuario', entidad='usuario',
                campos=usuario_campos(), accion=url_for('usuario_editar', id=id),
                item=request.form, con_imagen=False)

    return render_template('form.html', titulo='Editar Usuario', entidad='usuario',
        campos=usuario_campos(), accion=url_for('usuario_editar', id=id), item=item, con_imagen=False)

@app.route('/usuarios/eliminar/<int:id>', methods=['POST'])
@login_required
def usuario_eliminar(id):
    with get_db() as conn:
        conn.execute('DELETE FROM usuarios WHERE id=?',(id,))
    flash('Usuario eliminado','success')
    return redirect(url_for('usuarios'))

def usuario_campos():
    return [
        {'name':'nombre','label':'Nombre','type':'text','required':True},
        {'name':'email','label':'Correo','type':'email','required':True},
        {'name':'password','label':'Contraseña','type':'password','required':False},
        {'name':'rol','label':'Rol','type':'select','opciones':['admin','usuario'],'required':True},
    ]

# ── CRUD PRODUCTOS ──
@app.route('/productos')
@login_required
def productos():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM productos ORDER BY id DESC').fetchall()
    return render_template('tabla.html', titulo='Productos', items=rows,
        columnas=['Imagen','ID','Nombre','Descripción','Precio','Stock','Creado'],
        campos_key=['imagen','id','nombre','descripcion','precio','stock','creado'],
        crear_url=url_for('producto_crear'), entidad='producto', con_imagen=True, img_col='imagen')

@app.route('/productos/crear', methods=['GET','POST'])
@login_required
def producto_crear():
    if request.method == 'POST':
        imagen = save_image(request.files.get('imagen'), 'prod')
        with get_db() as conn:
            conn.execute('INSERT INTO productos (nombre,descripcion,precio,stock,imagen) VALUES (?,?,?,?,?)',
                (request.form['nombre'],request.form['descripcion'],
                 request.form['precio'],request.form['stock'], imagen))
        flash('Producto creado','success')
        return redirect(url_for('productos'))
    return render_template('form.html', titulo='Nuevo Producto', entidad='producto',
        campos=producto_campos(), accion=url_for('producto_crear'), item=None, con_imagen=True, img_col='imagen')

@app.route('/productos/editar/<int:id>', methods=['GET','POST'])
@login_required
def producto_editar(id):
    with get_db() as conn:
        item = conn.execute('SELECT * FROM productos WHERE id=?',(id,)).fetchone()
        if request.method == 'POST':
            imagen = save_image(request.files.get('imagen'), 'prod')
            if not imagen:
                imagen = item['imagen']  # conservar imagen anterior
            conn.execute('UPDATE productos SET nombre=?,descripcion=?,precio=?,stock=?,imagen=? WHERE id=?',
                (request.form['nombre'],request.form['descripcion'],
                 request.form['precio'],request.form['stock'],imagen,id))
            flash('Producto actualizado','success')
            return redirect(url_for('productos'))
    return render_template('form.html', titulo='Editar Producto', entidad='producto',
        campos=producto_campos(), accion=url_for('producto_editar',id=id), item=item, con_imagen=True, img_col='imagen')

@app.route('/productos/eliminar/<int:id>', methods=['POST'])
@login_required
def producto_eliminar(id):
    with get_db() as conn:
        row = conn.execute('SELECT imagen FROM productos WHERE id=?',(id,)).fetchone()
        if row and row['imagen']:
            try: os.remove(os.path.join(UPLOAD_FOLDER, row['imagen']))
            except: pass
        conn.execute('DELETE FROM productos WHERE id=?',(id,))
    flash('Producto eliminado','success')
    return redirect(url_for('productos'))

def producto_campos():
    return [
        {'name':'nombre','label':'Nombre del producto','type':'text','required':True},
        {'name':'descripcion','label':'Descripción','type':'textarea','required':False},
        {'name':'precio','label':'Precio (S/.)','type':'number','required':True},
        {'name':'stock','label':'Stock (unidades)','type':'number','required':True},
    ]

# ── CRUD SERVICIOS ──
@app.route('/servicios')
@login_required
def servicios():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM servicios ORDER BY id DESC').fetchall()
    return render_template('tabla.html', titulo='Servicios', items=rows,
        columnas=['Imagen','ID','Nombre','Descripción','Precio','Duración','Creado'],
        campos_key=['imagen','id','nombre','descripcion','precio','duracion','creado'],
        crear_url=url_for('servicio_crear'), entidad='servicio', con_imagen=True, img_col='imagen')

@app.route('/servicios/crear', methods=['GET','POST'])
@login_required
def servicio_crear():
    if request.method == 'POST':
        imagen = save_image(request.files.get('imagen'), 'serv')
        with get_db() as conn:
            conn.execute('INSERT INTO servicios (nombre,descripcion,precio,duracion,imagen) VALUES (?,?,?,?,?)',
                (request.form['nombre'],request.form['descripcion'],
                 request.form['precio'],request.form['duracion'], imagen))
        flash('Servicio creado','success')
        return redirect(url_for('servicios'))
    return render_template('form.html', titulo='Nuevo Servicio', entidad='servicio',
        campos=servicio_campos(), accion=url_for('servicio_crear'), item=None, con_imagen=True, img_col='imagen')

@app.route('/servicios/editar/<int:id>', methods=['GET','POST'])
@login_required
def servicio_editar(id):
    with get_db() as conn:
        item = conn.execute('SELECT * FROM servicios WHERE id=?',(id,)).fetchone()
        if request.method == 'POST':
            imagen = save_image(request.files.get('imagen'), 'serv')
            if not imagen:
                imagen = item['imagen']
            conn.execute('UPDATE servicios SET nombre=?,descripcion=?,precio=?,duracion=?,imagen=? WHERE id=?',
                (request.form['nombre'],request.form['descripcion'],
                 request.form['precio'],request.form['duracion'],imagen,id))
            flash('Servicio actualizado','success')
            return redirect(url_for('servicios'))
    return render_template('form.html', titulo='Editar Servicio', entidad='servicio',
        campos=servicio_campos(), accion=url_for('servicio_editar',id=id), item=item, con_imagen=True, img_col='imagen')

@app.route('/servicios/eliminar/<int:id>', methods=['POST'])
@login_required
def servicio_eliminar(id):
    with get_db() as conn:
        row = conn.execute('SELECT imagen FROM servicios WHERE id=?',(id,)).fetchone()
        if row and row['imagen']:
            try: os.remove(os.path.join(UPLOAD_FOLDER, row['imagen']))
            except: pass
        conn.execute('DELETE FROM servicios WHERE id=?',(id,))
    flash('Servicio eliminado','success')
    return redirect(url_for('servicios'))

def servicio_campos():
    return [
        {'name':'nombre','label':'Nombre del servicio','type':'text','required':True},
        {'name':'descripcion','label':'Descripción','type':'textarea','required':False},
        {'name':'precio','label':'Precio (S/.)','type':'number','required':True},
        {'name':'duracion','label':'Duración','type':'text','required':False},
    ]

# ── CRUD CLIENTES ──
@app.route('/clientes')
@login_required
def clientes():
    with get_db() as conn:
        rows = conn.execute('SELECT * FROM clientes ORDER BY id DESC').fetchall()
    return render_template('tabla.html', titulo='Clientes', items=rows,
        columnas=['Foto','ID','Nombre','Correo','Teléfono','Dirección','Creado'],
        campos_key=['foto','id','nombre','email','telefono','direccion','creado'],
        crear_url=url_for('cliente_crear'), entidad='cliente', con_imagen=True, img_col='foto')

@app.route('/clientes/crear', methods=['GET','POST'])
@login_required
def cliente_crear():
    if request.method == 'POST':
        foto = save_image(request.files.get('foto'), 'cli')
        with get_db() as conn:
            conn.execute('INSERT INTO clientes (nombre,email,telefono,direccion,foto) VALUES (?,?,?,?,?)',
                (request.form['nombre'],request.form['email'],
                 request.form['telefono'],request.form['direccion'], foto))
        flash('Cliente creado','success')
        return redirect(url_for('clientes'))
    return render_template('form.html', titulo='Nuevo Cliente', entidad='cliente',
        campos=cliente_campos(), accion=url_for('cliente_crear'), item=None, con_imagen=True, img_col='foto')

@app.route('/clientes/editar/<int:id>', methods=['GET','POST'])
@login_required
def cliente_editar(id):
    with get_db() as conn:
        item = conn.execute('SELECT * FROM clientes WHERE id=?', (id,)).fetchone()

        if not item:
            flash('Cliente no encontrado', 'error')
            return redirect(url_for('clientes'))

        if request.method == 'POST':
            foto = save_image(request.files.get('foto'), 'cli')

            if not foto:
                foto = item['foto']

            conn.execute(
                'UPDATE clientes SET nombre=?, email=?, telefono=?, direccion=?, foto=? WHERE id=?',
                (
                    request.form['nombre'],
                    request.form['email'],
                    request.form['telefono'],
                    request.form['direccion'],
                    foto,
                    id
                )
            )

            flash('Cliente actualizado', 'success')
            return redirect(url_for('clientes'))

    return render_template(
        'form.html',
        titulo='Editar Cliente',
        entidad='cliente',
        campos=cliente_campos(),
        accion=url_for('cliente_editar', id=id),
        item=item,
        con_imagen=True,
        img_col='foto'
    )

@app.route('/clientes/eliminar/<int:id>', methods=['POST'])
@login_required
def cliente_eliminar(id):
    with get_db() as conn:
        row = conn.execute('SELECT foto FROM clientes WHERE id=?',(id,)).fetchone()
        if row and row['foto']:
            try: os.remove(os.path.join(UPLOAD_FOLDER, row['foto']))
            except: pass
        conn.execute('DELETE FROM clientes WHERE id=?',(id,))
    flash('Cliente eliminado','success')
    return redirect(url_for('clientes'))

def cliente_campos():
    return [
        {'name':'nombre','label':'Nombre completo','type':'text','required':True},
        {'name':'email','label':'Correo electrónico','type':'email','required':False},
        {'name':'telefono','label':'Teléfono','type':'text','required':False},
        {'name':'direccion','label':'Dirección','type':'text','required':False},
    ]

init_db()

if __name__ == '__main__':
    app.run(debug=True)