# Mi App Flask - CRUD Completo

## Estructura
```
mi-proyecto/
├── app.py               ← Backend Flask (rutas + lógica)
├── requirements.txt     ← Dependencias
├── Procfile             ← Para Render/Railway
├── render.yaml          ← Config automática Render
├── database.db          ← Se crea automático al correr
├── templates/
│   ├── base.html        ← Layout principal con navbar
│   ├── login.html       ← Página de login
│   ├── dashboard.html   ← Panel principal con stats
│   ├── tabla.html       ← Tabla genérica reutilizable
│   └── form.html        ← Formulario genérico reutilizable
└── static/
    ├── css/style.css    ← Estilos dark mode
    └── js/script.js     ← JS básico

```

## CRUD disponible
- 🔐 **Login / Logout** — Sesiones con hash SHA-256
- 👤 **Usuarios** — Crear, Editar, Eliminar, Listar
- 📦 **Productos** — Nombre, Descripción, Precio, Stock
- ⚙️  **Servicios** — Nombre, Descripción, Precio, Duración
- 👥 **Clientes** — Nombre, Correo, Teléfono, Dirección

## Correr local
```bash
pip install -r requirements.txt
python app.py
```
Abre: http://localhost:5000
Usuario demo: admin@demo.com / admin123

## Deploy en Render
1. Sube este proyecto a GitHub
2. En render.com → New Web Service → conecta el repo
3. Build: `pip install -r requirements.txt`
4. Start: `gunicorn app:app`
5. Agrega env var `SECRET_KEY` con valor aleatorio
6. ¡Deploy!
