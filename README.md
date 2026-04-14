# Ride Management API (Django + DRF)

This is a small REST API built for the Python/Django assessment.  
It manages users, rides, and ride events, with a focus on performance for the ride list endpoint.

## What is implemented

- Django REST Framework `ModelViewSet`s for:
  - `User`
  - `Ride`
  - `RideEvent`
- Auth + authorization:
  - Basic Auth / Session Auth
  - only users with `role=admin` can access API endpoints
- Ride listing supports:
  - pagination
  - filtering by `status` and `rider_email`
  - ordering by `pickup_time`
  - ordering by `distance_to_pickup` using request GPS coordinates
- `todays_ride_events` on each ride:
  - returns only events from the last 24 hours
  - avoids loading full historical event lists

## Tech stack

- Python 3.10
- Django 5
- Django REST Framework
- django-filter
- SQLite (local default)

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser --email admin@example.com
python manage.py runserver
```

Base path: `/api/`

- `/api/users/`
- `/api/rides/`
- `/api/ride-events/`

Standard CRUD is available through these viewsets.

## Ride list examples

Filter by status and rider email:

```text
/api/rides/?status=pickup&rider_email=rider@example.com
```

Sort by pickup time (newest first):

```text
/api/rides/?ordering=-pickup_time
```

Sort by distance to pickup location:

```text
/api/rides/?ordering=distance_to_pickup&pickup_latitude=40.7306&pickup_longitude=-73.9352
```

`distance_to_pickup` ordering requires both `pickup_latitude` and `pickup_longitude`.

## Performance approach

The ride list endpoint is designed to keep SQL query count low:

1. `select_related` loads rider + driver in the ride query.
2. filtered `Prefetch` loads only ride events from the last 24 hours.
3. pagination may add one count query.

In practice this is 2 queries for data, or 3 including pagination count.

## Running tests

```bash
python manage.py test
```

Current tests cover:

- admin-only access control
- last-24-hour event filtering
- filtering + distance sorting behavior
- query-count guardrail on ride list API

## Bonus SQL: trips over 1 hour by month and driver

Assumptions:

- pickup event description = `Status changed to pickup`
- dropoff event description = `Status changed to dropoff`

```sql
WITH pickup_dropoff AS (
    SELECT
        r.id_ride,
        r.id_driver,
        date_trunc('month', p.created_at) AS trip_month,
        MIN(p.created_at) AS pickup_at,
        MAX(d.created_at) AS dropoff_at
    FROM ride r
    JOIN ride_event p
      ON p.id_ride = r.id_ride
     AND p.description = 'Status changed to pickup'
    JOIN ride_event d
      ON d.id_ride = r.id_ride
     AND d.description = 'Status changed to dropoff'
     AND d.created_at >= p.created_at
    GROUP BY r.id_ride, r.id_driver, date_trunc('month', p.created_at)
)
SELECT
    to_char(pd.trip_month, 'YYYY-MM') AS month,
    CONCAT(u.first_name, ' ', LEFT(u.last_name, 1)) AS driver,
    COUNT(*) AS trips_over_1_hour
FROM pickup_dropoff pd
JOIN "user" u
  ON u.id_user = pd.id_driver
WHERE pd.dropoff_at - pd.pickup_at > INTERVAL '1 hour'
GROUP BY to_char(pd.trip_month, 'YYYY-MM'), CONCAT(u.first_name, ' ', LEFT(u.last_name, 1))
ORDER BY month, driver;
```

The SQL above is written in PostgreSQL style (`date_trunc`, `to_char`, interval syntax).
