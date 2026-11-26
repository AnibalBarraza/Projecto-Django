from django import forms
from ..models import Sala, Estudiante, Calificacion


class CursoForm(forms.ModelForm):
    class Meta:
        model = Sala
        fields = ["asignatura", "seccion", "semestre_actual", "anio_actual"]
        labels = {
            "asignatura": "Asignatura",
            "seccion": "Sección",
            "semestre_actual": "Semestre inicial",
            "anio_actual": "Año inicial",
        }

    def clean_semestre_actual(self):
        valor = self.cleaned_data["semestre_actual"]
        if valor not in (1, 2):
            raise forms.ValidationError("Selecciona semestre 1 o 2.")
        return valor

    def clean_anio_actual(self):
        valor = self.cleaned_data["anio_actual"]
        if not 1900 <= valor <= 2200:
            raise forms.ValidationError("Ingresa un año entre 1900 y 2200.")
        return valor


class EstudianteChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, estudiante):
        # Evita consultar la sala histórica desde Estudiante.__str__ por cada opción.
        return f"{estudiante.nombre} {estudiante.apellido}"


class NotaForm(forms.Form):
    tipo_evaluacion = forms.ChoiceField(
        label="Evaluación",
        choices=[("", "Selecciona una evaluación")] + Calificacion.TIPO_EVALUACION_CHOICES,
    )
    estudiante = EstudianteChoiceField(
        queryset=Estudiante.objects.none(), label="Estudiante"
    )
    nota = forms.DecimalField(
        min_value=1,
        max_value=7,
        decimal_places=2,
        label="Nota (1,0 a 7,0)",
        localize=True,
    )

    def __init__(self, *args, curso, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["estudiante"].queryset = curso.alumnos_inscritos.order_by(
            "apellido", "nombre"
        )


class PlanillaNotasForm(forms.Form):
    def __init__(self, *args, curso, **kwargs):
        super().__init__(*args, **kwargs)
        self.alumnos = list(
            curso.alumnos_inscritos.order_by("apellido", "nombre", "pk")
        )
        self.evaluaciones = Calificacion.TIPO_EVALUACION_CHOICES
        existentes = Calificacion.objects.filter(
            sala=curso,
            semestre=curso.semestre_actual,
            anio=curso.anio_actual,
            estudiante__in=self.alumnos,
            tipo_evaluacion__in=[tipo for tipo, _ in self.evaluaciones],
        ).order_by("pk")
        iniciales = {
            f"nota_{nota.estudiante_id}_{nota.tipo_evaluacion}": nota.nota
            for nota in existentes
        }
        self.filas = []
        for alumno in self.alumnos:
            campos = []
            for tipo, etiqueta in self.evaluaciones:
                nombre = f"nota_{alumno.pk}_{tipo}"
                self.fields[nombre] = forms.DecimalField(
                    required=False,
                    min_value=1,
                    max_value=7,
                    decimal_places=2,
                    localize=True,
                    initial=iniciales.get(nombre),
                    label=f"{alumno.nombre} {alumno.apellido} · {etiqueta}",
                    widget=forms.TextInput(
                        attrs={
                            "aria-label": f"{alumno.nombre} {alumno.apellido} · {etiqueta}",
                            "autocomplete": "off",
                            "class": "gradebook-input",
                            "inputmode": "decimal",
                            "placeholder": "—",
                        }
                    ),
                )
                campos.append(self[nombre])
            self.filas.append({"alumno": alumno, "campos": campos})

    def clean(self):
        datos = super().clean()
        if not any(valor is not None for valor in datos.values()):
            raise forms.ValidationError("Ingresa al menos una nota antes de guardar.")
        return datos

    def notas_a_guardar(self):
        return [
            {
                "estudiante": alumno,
                "tipo_evaluacion": tipo,
                "nota": self.cleaned_data[f"nota_{alumno.pk}_{tipo}"],
            }
            for alumno in self.alumnos
            for tipo, _ in self.evaluaciones
            if self.cleaned_data.get(f"nota_{alumno.pk}_{tipo}") is not None
        ]


class TareaForm(forms.Form):
    titulo = forms.CharField(max_length=200, label="Título")
    fecha_entrega = forms.DateField(
        label="Fecha de entrega", widget=forms.DateInput(attrs={"type": "date"})
    )
