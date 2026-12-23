from datetime import date

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import Event, Reservation


class EventHubAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.event = Event.objects.create(
            title='PyCon India 2025',
            venue='NIMHANS Convention Centre, Bangalore',
            date=date(2025, 9, 20),
            total_seats=5,
            available_seats=5,
            status='upcoming',
        )

    def test_create_event(self):
        payload = {
            'title': 'Django Day',
            'venue': 'Mumbai Tech Hub',
            'date': '2025-10-15',
            'total_seats': 100,
            'available_seats': 100,
            'status': 'upcoming',
        }
        response = self.client.post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['reservations_count'], 0)

    def test_create_event_invalid_seats(self):
        payload = {
            'title': 'Invalid Event',
            'venue': 'Nowhere',
            'date': '2025-10-15',
            'total_seats': 10,
            'available_seats': 20,
            'status': 'upcoming',
        }
        response = self.client.post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_and_filter_events(self):
        Event.objects.create(
            title='Past Summit',
            venue='Delhi Expo',
            date=date(2024, 5, 1),
            total_seats=50,
            available_seats=0,
            status='completed',
        )

        res_all = self.client.get('/api/events/')
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_all.data), 2)

        res_status = self.client.get('/api/events/?status=upcoming')
        self.assertEqual(len(res_status.data), 1)
        self.assertEqual(res_status.data[0]['title'], 'PyCon India 2025')

        res_venue = self.client.get('/api/events/?venue=bangalore')
        self.assertEqual(len(res_venue.data), 1)
        self.assertEqual(res_venue.data[0]['venue'], 'NIMHANS Convention Centre, Bangalore')

    def test_create_reservation_deducts_seats(self):
        payload = {
            'event': self.event.id,
            'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com',
            'seats_reserved': 2,
        }
        response = self.client.post('/api/reservations/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'confirmed')

        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 3)

        event_res = self.client.get(f'/api/events/{self.event.id}/')
        self.assertEqual(event_res.data['reservations_count'], 1)

    def test_overbooking_returns_400(self):
        payload = {
            'event': self.event.id,
            'attendee_name': 'Aarav Patel',
            'attendee_email': 'aarav@example.com',
            'seats_reserved': 6,
        }
        response = self.client.post('/api/reservations/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Only 5 seat(s) available.', str(response.data))

        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 5)

    def test_reserve_zero_seats_returns_400(self):
        payload = {
            'event': self.event.id,
            'attendee_name': 'Zero User',
            'attendee_email': 'zero@example.com',
            'seats_reserved': 0,
        }
        response = self.client.post('/api/reservations/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reserve_completed_event_returns_400(self):
        completed = Event.objects.create(
            title='Completed Event',
            venue='Pune Hall',
            date=date(2024, 1, 1),
            total_seats=10,
            available_seats=10,
            status='completed',
        )
        payload = {
            'event': completed.id,
            'attendee_name': 'Late User',
            'attendee_email': 'late@example.com',
            'seats_reserved': 1,
        }
        response = self.client.post('/api/reservations/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancel_reservation_restores_seats(self):
        create_res = self.client.post(
            '/api/reservations/',
            {
                'event': self.event.id,
                'attendee_name': 'Priya Sharma',
                'attendee_email': 'priya@example.com',
                'seats_reserved': 3,
            },
            format='json',
        )
        res_id = create_res.data['id']
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 2)

        cancel_res = self.client.post(f'/api/reservations/{res_id}/cancel/')
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data['status'], 'cancelled')

        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 5)

        double_cancel = self.client.post(f'/api/reservations/{res_id}/cancel/')
        self.assertEqual(double_cancel.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filter_reservations_by_event_id(self):
        other_event = Event.objects.create(
            title='Other Event',
            venue='Chennai Arena',
            date=date(2025, 11, 1),
            total_seats=20,
            available_seats=20,
            status='upcoming',
        )
        Reservation.objects.create(
            event=self.event,
            attendee_name='User One',
            attendee_email='one@example.com',
            seats_reserved=1,
        )
        Reservation.objects.create(
            event=other_event,
            attendee_name='User Two',
            attendee_email='two@example.com',
            seats_reserved=2,
        )

        res = self.client.get(f'/api/reservations/?event_id={self.event.id}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['attendee_name'], 'User One')

    def test_middleware_logs_request(self):
        with self.assertLogs('events.middleware', level='INFO') as log_ctx:
            self.client.get('/api/events/')
        self.assertTrue(any('GET /api/events/ - 200' in msg for msg in log_ctx.output))
