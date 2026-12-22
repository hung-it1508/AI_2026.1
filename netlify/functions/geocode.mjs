export const config = { path: ['/api/search', '/api/reverse'] };

const bbox = '105.835,21.039,105.852,21.052';
const cacheHeaders = { 'Cache-Control': 'public, max-age=300, s-maxage=1800' };

function normalizePlace(feature) {
  const [lon, lat] = feature.geometry?.coordinates ?? [];
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;

  const props = feature.properties ?? {};
  const street = [props.housenumber, props.street].filter(Boolean).join(' ');
  const names = [props.name, street, props.locality, props.district, props.city, props.postcode, props.country];
  const displayName = [...new Set(names.filter(Boolean))].join(', ');
  if (!displayName) return null;

  return {
    lat: String(lat),
    lon: String(lon),
    display_name: displayName,
    address: {
      road: props.street,
      amenity: props.osm_key === 'amenity' ? props.name : undefined,
      neighbourhood: props.locality,
      city_district: props.district,
      city: props.city,
      postcode: props.postcode,
      country: props.country,
    },
  };
}

export default async function geocode(request) {
  if (request.method !== 'GET') {
    return Response.json({ error: 'Phương thức không được hỗ trợ.' }, { status: 405, headers: { Allow: 'GET' } });
  }

  const { pathname, searchParams } = new URL(request.url);
  const reverse = pathname === '/api/reverse';
  const upstream = new URL(reverse ? 'reverse' : 'api/', 'https://photon.komoot.io');

  if (reverse) {
    const lat = searchParams.get('lat');
    const lon = searchParams.get('lon');
    if (!lat?.trim() || !lon?.trim() || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon)) ||
        Math.abs(Number(lat)) > 90 || Math.abs(Number(lon)) > 180) {
      return Response.json({ error: 'Tọa độ không hợp lệ.' }, { status: 400 });
    }
    upstream.search = new URLSearchParams({ lat, lon, limit: '1' });
  } else {
    const query = searchParams.get('q')?.trim() ?? '';
    if (query.length < 3 || query.length > 200) {
      return Response.json({ error: 'Từ khóa phải có từ 3 đến 200 ký tự.' }, { status: 400 });
    }
    const rawLimit = Number(searchParams.get('limit') ?? 10);
    const limit = Number.isInteger(rawLimit) ? Math.min(20, Math.max(1, rawLimit)) : 10;
    upstream.search = new URLSearchParams({ q: query, bbox, limit: String(limit) });
  }

  try {
    const result = await fetch(upstream, {
      headers: { Accept: 'application/geo+json, application/json', 'User-Agent': 'PathFinder-TrucBach/1.0 (https://github.com/hung-it1508/AI_2026.1)' },
      signal: AbortSignal.timeout(7000),
    });
    if (!result.ok) throw new Error('Geocoder HTTP ' + result.status);
    const { features } = await result.json();
    const places = features.map(normalizePlace).filter(Boolean);
    return Response.json(reverse ? places[0] ?? { display_name: '', address: {} } : places, { headers: cacheHeaders });
  } catch (error) {
    console.error('Photon request failed:', error.message);
    return Response.json({ error: 'Không thể kết nối dịch vụ địa chỉ.' }, { status: 502 });
  }
}
