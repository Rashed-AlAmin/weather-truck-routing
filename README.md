# Weather-Aware Truck Routing

Live: https://weather-truck-routing-8xcp.onrender.com (the first visit may take a minute
while the free server wakes up)

Give it a start, a finish, a departure time and a load weight. It finds three
routes, checks the weather at the hour the truck arrives at each checkpoint, and
recommends the best route. A slider shows the weather risk along the routes for
the next 48 hours.

Django does all the thinking. React gets the weather and shows the result.

## Run it

You need Python 3.12 or newer and Node 22 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cd frontend
npm install
npm run build
cd ..

python manage.py runserver
```

Then open http://127.0.0.1:8000. There are no keys and no database to set up.
Run the tests with `python manage.py test`.

To work on the React code, keep Django running and start `npm run dev` in
`frontend/` too.

## How it works

The page makes three requests:

- `GET /api/routes/`: Django does steps 1 to 4 and answers which weather it needs.
- Open-Meteo: the browser asks for that weather itself (step 5).
- `POST /api/plan/`: the browser sends the weather to Django, which does steps 6
  and 7. The routes are remembered from the first request.

The steps:

1. **Read the form** (`views.py`). Wrong input gets a clear error message.
2. **Find the places** (`geocoding.py`). "City, ST" is looked up in our own list of
   US towns (`towns.py`). Anything else, like a street address, is searched on
   OpenStreetMap. The time zone of the start (`time_zone.py`) comes from a small
   offline package.
3. **Get three routes** (`routing.py`). We ask OSRM for alternatives. It often
   gives only one or two, so we then ask for routes through a point to the left or
   right of the middle of the trip. We drop routes that are copies or far too slow.
4. **Place the checkpoints** (`checkpoints.py`) every 10, 25 or 50 miles, with the
   arrival time at each one.
5. **Get the weather** (`frontend/src/weather.js`). One request to Open-Meteo brings
   every hour for every checkpoint. Django writes this request and checks the
   answer (`weather.py`).
6. **Rate the risk** (`risk.py`) with the tables and load rules from the task.
7. **Rank the routes** (`recommend.py`).

`trip.py` runs these steps in order: `prepare_trip`, then `plan_trip`.

While the user types a town, `TownInput.jsx` asks `GET /api/towns/` for suggestions
from the same list, biggest cities first.

In `frontend/src`, `App.jsx` holds the state, `RouteMap.jsx` draws the map, and
`heatmap.js` draws the colored band. The server sends all 49 hours at once, so
moving the slider only changes colors. It makes no new requests.

## Risk rules

A value on a limit belongs to the higher level. The only exceptions are rain and
snow at No Travel, because the task says "more than".

| | Moderate from | High from | Severe from | No Travel |
| --- | --- | --- | --- | --- |
| Wind (mph) | 25 | 35 | 45 | 55 or more |
| Rain (in/hr) | 0.10 | 0.25 | 0.50 | more than 1.00 |
| Snow (in/hr) | 0.5 | 1.0 | 2.0 | more than 3.0 |

- 34.5 mph is still Moderate, because High starts at 35.
- High wind with a load over 40,000 lb becomes Severe.
- Severe wind with a load over 30,000 lb becomes No Travel.
- The risk of a checkpoint is its worst condition.

## Choices I made

- **The browser gets the weather.** At first Django did it, and it worked on my
  laptop. Online every trip failed, because the free weather limit counts per
  internet address and a free host shares its address with other apps. Now every
  visitor uses their own limit.
- **Towns do not need the internet.** OpenStreetMap's free place search stopped
  answering my free host, which shares its address with other apps. Towns now come from
  a file in the project. A street address can still fail online, with a clear message.
- **Django checks the weather it gets back.** The places, the number of hours and the
  numbers must fit the routes. A visitor could still send false weather, but only
  their own result would be wrong, because nothing is saved.
- **No CSRF check.** There are no logins or cookies, so a request from another site
  could not do anything in the name of a visitor.
- **No Travel comes first.** The task does not rank it, so fewest No Travel miles is
  the first rule. If every route has some, the app says not to drive.
- **Risk is counted in miles.** Each checkpoint stands for the road halfway back and
  halfway ahead. The average risk is also weighted by these miles.
- **Average risk has one decimal.** Otherwise a difference of 0.01 could cost the
  driver an extra hour. When it is a tie, the shorter time wins.
- **Three different routes.** At least 20% of the road must be different. We prefer
  routes up to 50% slower than the fastest, and never go over twice the time. If
  there are not three, the app says so.
- **Time zone.** The departure is the local time at the start, and all times are
  shown in that time zone. Inside, everything is UTC.
- **Hour 0 of the slider** is the hour of departure, not the current time.
- **Wind** is the steady wind speed, not the gusts.
- **Trips after the end of the forecast** get an error, because we do not guess.
  The forecast covers 16 days.

## Limits

- Driving times come from OSRM, which uses car speeds and no rest breaks. A real
  truck arrives later, mostly on long trips.
- Arrival times leave out the time lost in turns, about 1 to 2.5 minutes per trip.
- OSRM does not know about low bridges or roads closed for trucks.
- The free weather service allows 600 places per minute, 5,000 per hour and 10,000
  per day, for each internet address. Every checkpoint counts as one place. When a
  limit is reached, the app asks the user to try again later.
- On very long trips with 10-mile spacing, neighbouring checkpoints share a
  forecast, and the app says so.
- The free map services allow about one request per second, so a new trip usually
  takes 5 to 20 seconds. Asking again is fast, because we remember the routes for an
  hour, or for five minutes if we found fewer than three.

## Put it online

One web service is enough, because Django also serves the React files.

- Build: `pip install -r requirements.txt && cd frontend && npm ci && npm run build`
- Start: `gunicorn config.wsgi --workers 1 --threads 8 --timeout 120`
- Settings: `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` (a long random text) and
  `DJANGO_ALLOWED_HOSTS` (the name of the site, without https://)

On [Render](https://render.com), also set `PYTHON_VERSION=3.14.4` and
`NODE_VERSION=22.22.1`, the versions this was tested with. A free Render service
sleeps after 15 minutes without visitors and takes about a minute to wake up.

Keep one worker, so the one-request-per-second rule holds for all visitors.

## Services

- Routes: [OSRM](https://project-osrm.org) public server
- Weather: [Open-Meteo](https://open-meteo.com), CC BY 4.0, free for non-commercial use
- Town names and positions: US Census Bureau, 2024 Gazetteer (public domain)
- Map and place search: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
