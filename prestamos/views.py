# prestamos/views.py
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import connection
from .forms import ReservaForm, RegistroForm
from .models import Solicitante, Equipo, Reserva, Prestamo, DetalleReserva
from django.db.models import Count
from django.utils import timezone

# 1. Vista de Inicio (Landing Page)
def home_view(request):
    return render(request, 'home.html')

# 2. Vista de Registro
def registro_view(request):
    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            user = form.save()
            Solicitante.objects.create(
                nombre=user.username, 
                correo=f"{user.username}@test.com", 
                documento=b'Pendiente'
            )
            login(request, user)
            messages.success(request, "¡Cuenta creada exitosamente!")
            return redirect('dashboard')
    else:
        form = RegistroForm()
    return render(request, 'registration/registro.html', {'form': form})

# 3. Vista del Panel del Usuario (Dashboard)
@login_required(login_url='login')
def dashboard_view(request):
    # Si es administrador, le mostramos el panel de control global
    if request.user.is_superuser:
        total_equipos = Equipo.objects.count()
        equipos_disponibles = Equipo.objects.filter(estado='Disponible').count()
        total_reservas = Reserva.objects.count()
        
        # Préstamos que no se han devuelto
        prestamos_activos = Prestamo.objects.filter(devolucion__isnull=True).count()
        
        # Reservas confirmadas que no tienen préstamo (Por entregar)
        entregas_pendientes = DetalleReserva.objects.filter(
            reserva__estado='Confirmada',
            prestamo__isnull=True
        ).count()

        # Vencidas (La fecha de fin ya pasó y no han devuelto)
        vencidas = Prestamo.objects.filter(
            devolucion__isnull=True,
            detalle__reserva__fin__lt=timezone.now()
        ).count()

        context = {
            'es_admin': True,
            'total_equipos': total_equipos,
            'equipos_disponibles': equipos_disponibles,
            'total_reservas': total_reservas,
            'prestamos_activos': prestamos_activos,
            'entregas_pendientes': entregas_pendientes,
            'vencidas': vencidas,
        }
        return render(request, 'dashboard.html', context)

    # Si es un usuario normal, le mostramos sus reservas
    try:
        solicitante = Solicitante.objects.get(nombre=request.user.username)
        reservas = Reserva.objects.filter(solicitante=solicitante).order_by('-inicio')
    except Solicitante.DoesNotExist:
        reservas = []
        
    return render(request, 'dashboard.html', {'es_admin': False, 'reservas': reservas})


# 4. Vista para Crear Reserva
@login_required(login_url='login')
def crear_reserva_view(request):
    try:
        solicitante_actual = Solicitante.objects.get(nombre=request.user.username)
    except Solicitante.DoesNotExist:
        messages.error(request, "Error: No tienes un perfil de solicitante creado.")
        return redirect('dashboard')

    # Calcular el stock (como ya lo tenías)
    from django.db.models import Count
    stock_disponible = Equipo.objects.filter(estado='Disponible') \
        .values('categoria__nombre') \
        .annotate(cantidad=Count('id_equipo')) \
        .order_by('categoria__nombre')

    if request.method == 'POST':
        form = ReservaForm(request.POST)
        if form.is_valid():
            equipo_seleccionado = form.cleaned_data['equipo']
            id_equipo = equipo_seleccionado.id_equipo
            inicio = form.cleaned_data['inicio']
            fin = form.cleaned_data['fin']

            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "CALL sp_crear_reserva(%s, %s, %s, %s)", 
                        [solicitante_actual.id_solicitante, id_equipo, inicio, fin]
                    )
                messages.success(request, "¡Reserva creada exitosamente :3!")
                return redirect('dashboard') 
            except Exception as e:
                error_msg = str(e)
                # Si el error es por conflicto de horario, buscamos las fechas ocupadas
                if "Conflicto" in error_msg:
                    from .models import DetalleReserva
                    # Buscamos las reservas activas de este equipo
                    reservas_ocupadas = DetalleReserva.objects.filter(
                        equipo=equipo_seleccionado,
                        reserva__estado='Confirmada'
                    ).values_list('reserva__inicio', 'reserva__fin')
                    
                    # Formateamos las fechas para que se vean bonitas
                    #fechas_str = ""
                    #for ini, fin_ocup in reservas_ocupadas:
                     #   fechas_str += f"• Del {ini.strftime('%d/%m/%Y %H:%M')} al {fin_ocup.strftime('%d/%m/%Y %H:%M')} \n"
                    
                    messages.error(request, f"El equipo {equipo_seleccionado.inventario} no está disponible en esas fechas. Ya está reservado ")
                    #en:\n{fechas_str}
                else:
                    # Si es otro tipo de error, mostramos uno genérico
                    messages.error(request, "Error en la base de datos. Por favor, intenta con otros datos.")
                
                return redirect('crear_reserva')
    else:
        form = ReservaForm()

    return render(request, 'prestamos/crear_reserva.html', {
        'form': form,
        'stock_disponible': stock_disponible
    })

# 5. Vista para listar equipos pendientes de devolución (CORREGIDA)
@login_required(login_url='login')
def lista_devoluciones_view(request):
    if request.user.is_superuser:
        prestamos_activos = Prestamo.objects.filter(devolucion__isnull=True).order_by('entrega')
        historial = Prestamo.objects.filter(devolucion__isnull=False).order_by('-devolucion')[:20]
    else:
        try:
            solicitante = Solicitante.objects.get(nombre=request.user.username)
            prestamos_activos = Prestamo.objects.filter(
                devolucion__isnull=True,
                detalle__reserva__solicitante=solicitante
            ).order_by('entrega')
            
            historial = Prestamo.objects.filter(
                devolucion__isnull=False,
                detalle__reserva__solicitante=solicitante
            ).order_by('-devolucion')[:20]
        except Solicitante.DoesNotExist:
            prestamos_activos = []
            historial = []

    return render(request, 'devoluciones.html', {
        'prestamos': prestamos_activos,
        'historial': historial
    })

# 6. Vista para procesar la devolución (LA QUE SE HABÍA BORRADO)
@login_required(login_url='login')
def registrar_devolucion_view(request):
    if request.method == 'POST':
        id_prestamo = request.POST.get('id_prestamo')
        descripcion_dano = request.POST.get('descripcion_dano')

        # Seguridad: Validar que el usuario sea dueño del préstamo (si no es admin)
        if not request.user.is_superuser:
            try:
                solicitante = Solicitante.objects.get(nombre=request.user.username)
                Prestamo.objects.get(
                    id_prestamo=id_prestamo,
                    detalle__reserva__solicitante=solicitante
                )
            except (Solicitante.DoesNotExist, Prestamo.DoesNotExist):
                messages.error(request, "Error: No tienes permiso para devolver este equipo.")
                return redirect('lista_devoluciones')

        if not descripcion_dano or descripcion_dano.strip() == "":
            descripcion_dano = None

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "CALL sp_registrar_devolucion(%s, %s)", 
                    [id_prestamo, descripcion_dano]
                )
            
            if descripcion_dano:
                messages.success(request, "Devolución registrada CON daño. El equipo está En revisión.")
            else:
                messages.success(request, "Devolución registrada SIN daño. El equipo vuelve a estar Disponible.")
                
        except Exception as e:
            messages.error(request, f"Error de BD: {e}")
            
        return redirect('lista_devoluciones')

    return redirect('lista_devoluciones')

# 7. Vista de Reportes (PIVOT, DENSE_RANK y CASE)
@login_required(login_url='login')
def reportes_view(request):
    if not request.user.is_superuser:
        messages.error(request, "No tienes permisos para ver esta sección.")
        return redirect('dashboard')

    pivot_data = []
    ranking_data = []
    clasificacion_data = []
    columnas_pivot = []

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM crosstab(
                    'SELECT c."Nombre"::text, EXTRACT(MONTH FROM p."Entrega")::text, COUNT(*)::int
                     FROM "Categorias" c
                     JOIN "Equipos" e ON c."IdCategoria" = e."IdCategoria"
                     JOIN "DetalleReservas" dr ON e."IdEquipo" = dr."IdEquipo"
                     JOIN "Prestamos" p ON dr."IdDetalle" = p."IdDetalle"
                     GROUP BY c."Nombre", EXTRACT(MONTH FROM p."Entrega")
                     ORDER BY 1, 2',
                    'SELECT m FROM generate_series(1,12) m'
                ) AS ct(
                    "Categoria" text, 
                    "Ene" int, "Feb" int, "Mar" int, "Abr" int, "May" int, "Jun" int, 
                    "Jul" int, "Ago" int, "Sep" int, "Oct" int, "Nov" int, "Dic" int
                );
            """)
            columnas_pivot = [col[0] for col in cursor.description]
            pivot_data = cursor.fetchall()

            cursor.execute("SELECT * FROM vw_ranking_categorias;")
            ranking_data = cursor.fetchall()

            cursor.execute("SELECT * FROM vw_clasificacion_devoluciones;")
            clasificacion_data = cursor.fetchall()

    except Exception as e:
        messages.error(request, f"Error al cargar reportes: {e}")

    context = {
        'columnas_pivot': columnas_pivot,
        'pivot_data': pivot_data,
        'ranking_data': ranking_data,
        'clasificacion_data': clasificacion_data,
    }
    return render(request, 'reportes.html', context)

    # 8. Panel de Gestión para el Administrador (Entregas y Recepciones)
@login_required(login_url='login')
def gestion_almacen_view(request):
    if not request.user.is_superuser:
        messages.error(request, "Acceso denegado. Solo el encargado de almacén puede ver esto.")
        return redirect('dashboard')

    # 1. Buscar reservas confirmadas que AÚN NO han sido entregadas (No tienen registro en Prestamos)
    from .models import DetalleReserva
    reservas_por_entregar = DetalleReserva.objects.filter(
        reserva__estado='Confirmada',
        prestamo__isnull=True # Si no tiene préstamo, no se ha entregado
    ).order_by('reserva__inicio')

    # 2. Buscar préstamos activos (Entregados pero sin devolver)
    prestamos_activos = Prestamo.objects.filter(devolucion__isnull=True).order_by('entrega')

    return render(request, 'gestion_almacen.html', {
        'reservas_por_entregar': reservas_por_entregar,
        'prestamos_activos': prestamos_activos
    })

# 9. Procesar la Entrega (Cuando el Admin le da el equipo al usuario)
@login_required(login_url='login')
def procesar_entrega_view(request, id_detalle):
    if not request.user.is_superuser:
        return redirect('dashboard')

    try:
        with connection.cursor() as cursor:
            # Llamamos a nuestro procedimiento almacenado de entrega
            cursor.execute("CALL sp_entregar_equipo(%s)", [id_detalle])
        messages.success(request, "Equipo entregado exitosamente. Ahora aparece en las devoluciones del usuario.")
    except Exception as e:
        messages.error(request, f"Error al entregar: {e}")

    return redirect('gestion_almacen')