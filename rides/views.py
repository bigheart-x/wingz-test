from datetime import timedelta

from django.db.models import F, FloatField, Prefetch
from django.db.models.expressions import ExpressionWrapper
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter

from .filters import RideFilter
from .models import Ride, RideEvent, User
from .permissions import IsAdminRole
from .serializers import RideEventSerializer, RideSerializer, UserSerializer


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("id_user")
    serializer_class = UserSerializer
    permission_classes = [IsAdminRole]


class RideEventViewSet(viewsets.ModelViewSet):
    queryset = RideEvent.objects.select_related("id_ride").all().order_by("-created_at")
    serializer_class = RideEventSerializer
    permission_classes = [IsAdminRole]


class RideViewSet(viewsets.ModelViewSet):
    serializer_class = RideSerializer
    permission_classes = [IsAdminRole]
    filterset_class = RideFilter
    ordering_fields = ["pickup_time", "distance_to_pickup"]
    ordering = ["pickup_time"]
    filter_backends = [DjangoFilterBackend, OrderingFilter]

    def get_queryset(self):
        cutoff = timezone.now() - timedelta(hours=24)
        today_events_prefetch = Prefetch(
            "ride_events",
            queryset=RideEvent.objects.filter(created_at__gte=cutoff)
            .only("id_ride_event", "id_ride_id", "description", "created_at")
            .order_by("-created_at"),
            to_attr="todays_ride_events_prefetched",
        )

        queryset = (
            Ride.objects.select_related("id_rider", "id_driver")
            .prefetch_related(today_events_prefetch)
            .all()
        )

        ordering_param = self.request.query_params.get("ordering", "")
        needs_distance = ordering_param.lstrip("-") == "distance_to_pickup"
        if needs_distance:
            pickup_lat = self.request.query_params.get("pickup_latitude")
            pickup_lng = self.request.query_params.get("pickup_longitude")
            if pickup_lat is None or pickup_lng is None:
                raise ValidationError(
                    {
                        "detail": (
                            "pickup_latitude and pickup_longitude are required when ordering "
                            "by distance_to_pickup."
                        )
                    }
                )

            try:
                pickup_lat_f = float(pickup_lat)
                pickup_lng_f = float(pickup_lng)
            except ValueError as exc:
                raise ValidationError(
                    {"detail": "pickup_latitude and pickup_longitude must be numeric."}
                ) from exc

            # Sorting with squared distance avoids costly sqrt while preserving ordering.
            lat_delta = F("pickup_latitude") - pickup_lat_f
            lng_delta = F("pickup_longitude") - pickup_lng_f
            distance_expr = ExpressionWrapper(
                (lat_delta * lat_delta) + (lng_delta * lng_delta), output_field=FloatField()
            )
            queryset = queryset.annotate(distance_to_pickup=distance_expr)

        return queryset
