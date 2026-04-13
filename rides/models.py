from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("role", User.Roles.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Roles(models.TextChoices):
        ADMIN = "admin", "Admin"
        DRIVER = "driver", "Driver"
        RIDER = "rider", "Rider"
        OTHER = "other", "Other"

    id_user = models.BigAutoField(primary_key=True)
    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.OTHER)
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=30)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name", "phone_number"]

    objects = UserManager()

    class Meta:
        db_table = "user"
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["role"]),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} <{self.email}>"


class Ride(models.Model):
    class Statuses(models.TextChoices):
        EN_ROUTE = "en-route", "En Route"
        PICKUP = "pickup", "Pickup"
        DROPOFF = "dropoff", "Dropoff"

    id_ride = models.BigAutoField(primary_key=True)
    status = models.CharField(max_length=30, choices=Statuses.choices)
    id_rider = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="rides_as_rider", db_column="id_rider"
    )
    id_driver = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="rides_as_driver", db_column="id_driver"
    )
    pickup_latitude = models.FloatField()
    pickup_longitude = models.FloatField()
    dropoff_latitude = models.FloatField()
    dropoff_longitude = models.FloatField()
    pickup_time = models.DateTimeField()

    class Meta:
        db_table = "ride"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["pickup_time"]),
            models.Index(fields=["pickup_latitude", "pickup_longitude"]),
        ]

    def __str__(self):
        return f"Ride {self.id_ride}"


class RideEvent(models.Model):
    id_ride_event = models.BigAutoField(primary_key=True)
    id_ride = models.ForeignKey(Ride, on_delete=models.CASCADE, related_name="ride_events", db_column="id_ride")
    description = models.CharField(max_length=255)
    created_at = models.DateTimeField()

    class Meta:
        db_table = "ride_event"
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["id_ride", "created_at"]),
        ]

    def __str__(self):
        return f"RideEvent {self.id_ride_event}"
