from django.db import models

class Solicitante(models.Model):
    id_solicitante = models.AutoField(primary_key=True, db_column='IdSolicitante')
    nombre = models.CharField(max_length=100, db_column='Nombre')
    correo = models.CharField(max_length=150, unique=True, db_column='Correo')
    documento = models.BinaryField(db_column='Documento')

    class Meta:
        db_table = 'Solicitantes'

    def __str__(self):
        return self.nombre

class Categoria(models.Model):
    # Definimos las opciones cerradas
    class OpcionesCategoria(models.TextChoices):
        CAMARAS = 'Cámaras', 'Cámaras'
        MICROFONOS = 'Micrófonos', 'Micrófonos'
        AUDIO = 'Equipos de Audio', 'Equipos de Audio'
        ILUMINACION = 'Iluminación', 'Iluminación'
        TRIPODES = 'Trípodes y Soportes', 'Trípodes y Soportes'
        CABLES = 'Cables y Adaptadores', 'Cables y Adaptadores'

    id_categoria = models.AutoField(primary_key=True, db_column='IdCategoria')
    
    # Aplicamos las opciones al campo nombre
    nombre = models.CharField(
        max_length=80, 
        unique=True, 
        db_column='Nombre',
        choices=OpcionesCategoria.choices
    )

    class Meta:
        db_table = 'Categorias'

    def __str__(self):
        return self.nombre

class Equipo(models.Model):
    ESTADOS_CHOICES = [
        ('Disponible', 'Disponible'),
        ('Apartado', 'Apartado'),
        ('En uso', 'En uso'),
        ('En revisión', 'En revisión'),
        ('Agotado', 'Agotado'),
    ]
    id_equipo = models.AutoField(primary_key=True, db_column='IdEquipo')
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, db_column='IdCategoria')
    inventario = models.CharField(max_length=30, unique=True, db_column='Inventario', blank=True, null=True)
    estado = models.CharField(max_length=20, db_column='Estado', choices=ESTADOS_CHOICES, default='Disponible')

    class Meta:
        db_table = 'Equipos'

    def __str__(self):
        return f"{self.inventario} - {self.categoria.nombre} ({self.estado})"

class Reserva(models.Model):
    ESTADOS_RESERVA = [
        ('Pendiente', 'Pendiente'),
        ('Confirmada', 'Confirmada'),
        ('Cancelada', 'Cancelada'),
        ('Completada', 'Completada'),
        ('Apartado', 'Apartado')
    ]
    id_reserva = models.AutoField(primary_key=True, db_column='IdReserva')
    folio = models.BigIntegerField(unique=True, db_column='Folio')
    solicitante = models.ForeignKey(Solicitante, on_delete=models.PROTECT, db_column='IdSolicitante')
    inicio = models.DateTimeField(db_column='Inicio')
    fin = models.DateTimeField(db_column='Fin')
    estado = models.CharField(max_length=20, db_column='Estado', choices=ESTADOS_RESERVA, default='Pendiente')

    class Meta:
        db_table = 'Reservas'
        constraints = [
            models.CheckConstraint(condition=models.Q(fin__gt=models.F('inicio')), name='chk_fin_posterior_inicio')
        ]

    def __str__(self):
        return f"Folio: {self.folio} - {self.solicitante.nombre}"

class DetalleReserva(models.Model):
    id_detalle = models.AutoField(primary_key=True, db_column='IdDetalle')
    reserva = models.ForeignKey(Reserva, on_delete=models.CASCADE, db_column='IdReserva')
    equipo = models.ForeignKey(Equipo, on_delete=models.PROTECT, db_column='IdEquipo')

    class Meta:
        db_table = 'DetalleReservas'

class Prestamo(models.Model):
    id_prestamo = models.AutoField(primary_key=True, db_column='IdPrestamo')
    detalle = models.OneToOneField(DetalleReserva, on_delete=models.PROTECT, db_column='IdDetalle')
    entrega = models.DateTimeField(db_column='Entrega')
    devolucion = models.DateTimeField(null=True, blank=True, db_column='Devolucion')

    class Meta:
        db_table = 'Prestamos'

class Incidencia(models.Model):
    id_incidencia = models.AutoField(primary_key=True, db_column='IdIncidencia')
    prestamo = models.ForeignKey(Prestamo, on_delete=models.CASCADE, db_column='IdPrestamo')
    fecha = models.DateTimeField(auto_now_add=True, db_column='Fecha')
    descripcion = models.BinaryField(db_column='Descripcion')

    class Meta:
        db_table = 'Incidencias'