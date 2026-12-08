from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from prestamos import views

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Rutas principales
    path('', views.home_view, name='home'), 
    path('dashboard/', views.dashboard_view, name='dashboard'),
    
    # Autenticación
    path('registro/', views.registro_view, name='registro'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Reservas
    path('reservar/', views.crear_reserva_view, name='crear_reserva'),
    path('devoluciones/', views.lista_devoluciones_view, name='lista_devoluciones'),
    path('devoluciones/procesar/', views.registrar_devolucion_view, name='registrar_devolucion'),

    path('reportes/', views.reportes_view, name='reportes'),

        # Rutas de Gestión de Almacén (Admin)
    path('almacen/', views.gestion_almacen_view, name='gestion_almacen'),
    path('almacen/entregar/<int:id_detalle>/', views.procesar_entrega_view, name='procesar_entrega'),
]