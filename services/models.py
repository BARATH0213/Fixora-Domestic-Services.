from django.db import models
from django.templatetags.static import static


class Service(models.Model):
    """Represents a domestic service offered on the platform."""

    name = models.CharField(max_length=120, unique=True)
    description = models.TextField()
    image = models.FileField(upload_to='services/', blank=True, null=True)
    default_image = models.CharField(
        max_length=255,
        blank=True,
        help_text='Relative path under static/ used when no image is uploaded.',
    )
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} (₹{self.price})"

    def get_image_url(self):
        """Return uploaded media URL or fallback static image URL."""
        if self.image:
            return self.image.url
        if self.default_image:
            return static(self.default_image)
        return static('images/services/default_service.svg')
