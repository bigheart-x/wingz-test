from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Ride, RideEvent, User


class RideListAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            email="admin@example.com",
            password="admin12345",
            first_name="Admin",
            last_name="User",
            phone_number="123456789",
            role=User.Roles.ADMIN,
            is_staff=True,
        )
        self.rider = User.objects.create_user(
            email="rider@example.com",
            password="rider12345",
            first_name="Rider",
            last_name="One",
            phone_number="111111111",
            role=User.Roles.RIDER,
        )
        self.driver = User.objects.create_user(
            email="driver@example.com",
            password="driver12345",
            first_name="Driver",
            last_name="One",
            phone_number="222222222",
            role=User.Roles.DRIVER,
        )

        self.ride = Ride.objects.create(
            status=Ride.Statuses.PICKUP,
            id_rider=self.rider,
            id_driver=self.driver,
            pickup_latitude=40.7128,
            pickup_longitude=-74.0060,
            dropoff_latitude=40.7306,
            dropoff_longitude=-73.9352,
            pickup_time=timezone.now(),
        )

        RideEvent.objects.create(
            id_ride=self.ride,
            description="Status changed to pickup",
            created_at=timezone.now() - timedelta(hours=2),
        )
        RideEvent.objects.create(
            id_ride=self.ride,
            description="Historical event",
            created_at=timezone.now() - timedelta(days=2),
        )

        self.list_url = reverse("ride-list")

    def test_only_admin_role_can_access_api(self):
        non_admin = User.objects.create_user(
            email="viewer@example.com",
            password="viewer12345",
            first_name="Viewer",
            last_name="User",
            phone_number="333333333",
            role=User.Roles.OTHER,
        )
        self.client.force_authenticate(user=non_admin)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 403)

    def test_ride_list_filters_events_to_last_24_hours(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"][0]["todays_ride_events"]), 1)

    def test_ride_list_supports_filter_and_distance_sorting(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(
            self.list_url,
            {
                "status": "pickup",
                "rider_email": "rider@example.com",
                "ordering": "distance_to_pickup",
                "pickup_latitude": 40.7306,
                "pickup_longitude": -73.9352,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_ride_list_query_count_is_optimized(self):
        self.client.force_authenticate(user=self.admin_user)
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, 200)
        # count + rides with joined users + prefetched events
        self.assertLessEqual(len(ctx), 3)
