# Sistema de Préstamo de Equipo Audiovisual

Proyecto final para la materia de Gestión de Base de Datos.

## Tecnologías utilizadas
- Python 3.15 / Django 6.1
- PostgreSQL (Base de datos)
- Bootstrap 5 (Front-end)

## Características
- Gestión de usuarios y roles (Admin / Solicitante).
- Procedimientos almacenados para reservas y devoluciones.
- Triggers de auditoría y manejo de concurrencia (FOR UPDATE).
- Cifrado AES-256 para documentos e incidencias.
- Reportes avanzados (PIVOT, DENSE_RANK, CASE).

## Instalación local
1. Clonar el repositorio.
2. Crear un entorno virtual: `python -m venv venv`
3. Activar el entorno: `venv\Scripts\activate`
4. Instalar dependencias: `pip install -r requirements.txt`
5. Configurar PostgreSQL y crear la base de datos.
6. Ejecutar migraciones: `python manage.py migrate`
7. Iniciar el servidor: `python manage.py runserver`
