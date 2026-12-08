from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Equipo,DetalleReserva

class RegistroForm(UserCreationForm):
    username = forms.CharField(
        max_length=20,
        label="Nombre de usuario",
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Máximo 20 caracteres'}),
        help_text="Requerido. Máximo 20 caracteres. Letras, números y @/./+/-/_",
        error_messages={
            'max_length': 'El nombre de usuario no puede tener más de 20 caracteres.',
            'required': 'Este campo es obligatorio.'
        }
    )
    
    password1 = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'maxlength': 16}),
        help_text="Tu contraseña debe tener entre 8 y 16 caracteres.",
        error_messages={
            'required': 'Este campo es obligatorio.'
        }
    )
    password2 = forms.CharField(
        label="Confirmar contraseña",
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'maxlength': 16}),
        help_text="Ingresa la misma contraseña para verificación.",
        error_messages={
            'required': 'Este campo es obligatorio.'
        }
    )

    class Meta:
        model = User
        fields = ("username",)

class ReservaForm(forms.Form):
    # Filtramos los equipos disponibles que NO tengan ninguna reserva en el sistema
    equipos_libres = Equipo.objects.filter(estado='Disponible').exclude(
        id_equipo__in=DetalleReserva.objects.values_list('equipo_id', flat=True)
    )
    
    equipo = forms.ModelChoiceField(
        queryset=equipos_libres, 
        label="Equipo a reservar",
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    
    inicio = forms.DateTimeField(
        label="Fecha y hora de inicio",
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'})
    )
    fin = forms.DateTimeField(
        label="Fecha y hora de fin",
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'})
    )

    def clean_inicio(self):
        inicio = self.cleaned_data.get('inicio')
        if inicio and inicio < timezone.now():
            raise forms.ValidationError("La fecha de inicio no puede ser en el pasado. Por favor selecciona una fecha y hora actual o futura.")
        return inicio