from django.contrib import admin
from .models import Solicitante, Categoria, Equipo, Reserva, DetalleReserva, Prestamo, Incidencia

admin.site.register(Solicitante)
admin.site.register(Categoria)
admin.site.register(Equipo)
admin.site.register(Reserva)
admin.site.register(DetalleReserva)
admin.site.register(Prestamo)
admin.site.register(Incidencia)