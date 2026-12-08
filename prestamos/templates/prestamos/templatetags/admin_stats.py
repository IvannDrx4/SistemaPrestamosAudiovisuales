# prestamos/templatetags/admin_stats.py
from django import template
from django.utils import timezone
from prestamos.models import DetalleReserva, Prestamo
from datetime import timedelta

register = template.Library()

@register.simple_tag
def get_admin_reminders():
    now = timezone.now()
    next_week = now + timedelta(days=7)

    # 1. Entregas pendientes (Reservas confirmadas que no se han entregado)
    entregas_pendientes = DetalleReserva.objects.filter(
        reserva__estado='Confirmada',
        prestamo__isnull=True
    ).order_by('reserva__inicio')

    # 2. Préstamos activos (Aún no devueltos)
    prestamos_activos = Prestamo.objects.filter(devolucion__isnull=True)

    # 3. Vencidas (La fecha de fin ya pasó y no han devuelto)
    vencidas = prestamos_activos.filter(detalle__reserva__fin__lt=now)

    # 4. Vencen hoy (La fecha de fin es hoy)
    vencen_hoy = prestamos_activos.filter(detalle__reserva__fin__date=now.date())

    # 5. Vencen pronto (La fecha de fin es en los próximos 7 días)
    vencen_pronto = prestamos_activos.filter(
        detalle__reserva__fin__gt=now,
        detalle__reserva__fin__lte=next_week
    )

    return {
        'entregas_pendientes': entregas_pendientes,
        'vencidas': vencidas,
        'vencen_hoy': vencen_hoy,
        'vencen_pronto': vencen_pronto,
    }