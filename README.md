# EventHub

EventHub is a backend API for a simple event ticketing platform built with Django and Django REST Framework. With it, users can list and filter events, book seats, and cancel reservations.

## How to Run the Project

1. **Create and activate a virtual environment**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   *(On Mac/Linux: `source .venv/bin/activate`)*

2. **Install the required packages**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run migrations**
   ```bash
   python manage.py migrate
   ```

4. **Start the server**
   ```bash
   python manage.py runserver
   ```
   The API runs at `http://127.0.0.1:8000/api/`.

5. **Run the tests**
   ```bash
   python manage.py test
   ```

## What Each Endpoint Does

### Events
- `GET /api/events/` - Lists all events ordered by date. You can filter with `?status=upcoming` or `?venue=bangalore`.
- `POST /api/events/` - Creates a new event. Checks that `available_seats` is not more than `total_seats`.
- `GET /api/events/{id}/` - Shows one event along with `reservations_count` (counts only confirmed reservations).
- `PUT` / `PATCH /api/events/{id}/` - Updates an event.
- `DELETE /api/events/{id}/` - Deletes an event and its reservations.

### Reservations
- `GET /api/reservations/` - Lists all reservations (newest first). You can filter with `?event_id=1`.
- `POST /api/reservations/` - Books seats for an event. It checks that at least 1 seat is requested, the event is `upcoming` or `ongoing`, and enough seats are left. If everything is valid, it reduces `available_seats` on the event and creates the reservation.
- `GET /api/reservations/{id}/` - Shows one reservation.
- `PUT` / `PATCH /api/reservations/{id}/` - Updates a reservation.
- `DELETE /api/reservations/{id}/` - Deletes a reservation.
- `POST /api/reservations/{id}/cancel/` - Cancels a reservation and adds the reserved seats back to the event. If it is already cancelled, it returns `400 Bad Request`.

## Logging Middleware

`events/middleware.py` has a `RequestLoggingMiddleware` that logs the HTTP method, path, status code, and how long each request took right in the terminal.

## Design Decision

I kept the seat deduction directly inside `ReservationSerializer.create()` instead of making the user send a second request to update the event. After validation confirms the event is still open and has enough seats, it reduces `available_seats` and saves the reservation together in one place. For cancellations, I used a separate `POST /api/reservations/{id}/cancel/` action that first checks if the reservation is already cancelled so seats don't get added back twice, then restores the seats and changes the status to `cancelled`. For a real production app with lots of people booking at the same time, I would also wrap this in `transaction.atomic()` to avoid race conditions.

## Postman Screenshots

1. **Successful reservation (`201 Created`)**
   ![Successful Reservation](screenshots/01_reservation_created_201.png)

2. **Overbooking failure (`400 Bad Request`)**
   ![Overbooking Error](screenshots/02_overbooking_error_400.png)

3. **Successful cancellation (`200 OK`)**
   ![Successful Cancellation](screenshots/03_reservation_cancelled_200.png)
