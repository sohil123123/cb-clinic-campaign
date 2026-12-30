#!/usr/bin/env python3
"""Build the clinic landing pages and the central Delhi page from clinic-template/index.html and clinics.json.

Run at deploy (see .github/workflows/deploy.yml) or locally:
    python3 scripts/build-clinics.py
Writes physiotherapy-near-me-<slug>/index.html for each clinic (generated, git-ignored) and
physiotherapy-near-me-delhi/index.html (the central page, committed for visibility), then the same set again
for the spine-care pages: spine-care-back-neck-pain-near-me-<slug>/ and spine-care-back-neck-pain-near-me-delhi/,
and the knee and joint pain pages: knee-joint-pain-near-me-<slug>/ and knee-joint-pain-near-me-delhi/.

The central page carries the routing rules from routing.json and geo-clinics.json inline: when an
ad click names a clinic area (keyword alias), or the keyword is neutral or Delhi-wide and Google places the visitor near a clinic (loc),
the page hands over to that clinic's page with the ad parameters plus r=<decision>&rk=<keyword class>.
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://book.cbphysiotherapy.in'
ANALYTICS_V = '20261217a'
CENTRAL_TEL = '+911140846393'
CENTRAL_DISPLAY = '011 4084 6393'
PIN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-7.2-7-12a7 7 0 0 1 14 0c0 4.8-7 12-7 12Z"/><circle cx="12" cy="9" r="2.5"/></svg>'
PHONE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3 4 4c-2 6 10 18 16 16l1-3-5-3-2 2c-3-1-5-3-6-6l2-2z"/></svg>'

with open(os.path.join(ROOT, 'clinic-template', 'index.html'), encoding='utf-8') as f:
    TEMPLATE = f.read()
with open(os.path.join(ROOT, 'clinics.json'), encoding='utf-8') as f:
    DATA = json.load(f)
with open(os.path.join(ROOT, 'routing.json'), encoding='utf-8') as f:
    ROUTING = json.load(f)
with open(os.path.join(ROOT, 'geo-clinics.json'), encoding='utf-8') as f:
    GEO = json.load(f)

e = html.escape
fmt_count = lambda n: f'{n:,}'
hours_label = lambda d: d.get('hours', 'every day, 9am to 8pm on weekdays and 10am to 7pm on Saturday and Sunday')


def open_label(d):
    h = d.get('open_hour', 9)
    return f'{h}am' if h < 12 else f'{h - 12}pm'


def close_label(d):
    h = d.get('close_hour', 20)
    return f'{h}am' if h < 12 else (f'{h - 12}pm' if h > 12 else '12pm')


def hour_label(h):
    return f'{h}am' if h < 12 else (f'{h - 12}pm' if h > 12 else '12pm')


def week_hours(d):
    wo, wc = d.get('weekend_open_hour', 10), d.get('weekend_close_hour', 19)
    return {'wk_open_hour': wo, 'wk_close_hour': wc, 'wk_open_label': hour_label(wo), 'wk_close_label': hour_label(wc)}


def maps_url(c):
    return 'https://www.google.com/maps/search/?api=1&query=' + html.escape((c['full'].replace(', ', ' ') + ' ' + c['where'])).replace(' ', '+')


def google_url(c):
    return f'https://www.google.com/maps?cid={c["cid"]}'


# Page families: the general physiotherapy pages and the spine-care (back and neck pain) pages share one template and
# one set of clinics; only the address prefix, the headlines and the default care area differ. V is the family being built.
VARIANTS = {
    'general': {'prefix': 'physiotherapy-near-me-', 'focus': ''},
    'spine': {'prefix': 'spine-care-back-neck-pain-near-me-', 'focus': 'spine',
              # The ad points at this mixed-case address; the same page is written there too, so the click needs no redirect.
              'alias': 'spine-care-Back-neck-Pain-near-me-delhi'},
    'knee': {'prefix': 'knee-joint-pain-near-me-', 'focus': 'joint'},
}
V = VARIANTS['general']


def spine_description(place, decomp):
    therapy = 'traction, robotic spinal decompression' if decomp == 'all' else 'traction, robotic spinal decompression (Dwarka and Greater Kailash)' if decomp == 'some' else 'traction'
    return (f'Physiotherapy for back pain, neck pain, sciatica and slip disc in {place}: a detailed spine assessment, manual therapy, {therapy}, '
            'Class 4 laser and TECAR, with a guided exercise plan so the pain stays away. First consultation with AI assessment free.')


def joint_description(place):
    return (f'Physiotherapy for knee pain, arthritis, frozen shoulder, hip and ankle pain in {place}: a detailed joint assessment, manual therapy, '
            'Class 4 laser and TECAR, with measured strengthening so the pain does not come back. First consultation with AI assessment free.')


def T(key, *a):
    """Text that differs between page families."""
    c = a[0] if a else None
    if V['focus'] == 'joint':
        return {
            'clinic_title': lambda: f'Knee & Joint Pain Physiotherapy in {c["short"]}, Delhi | Arthritis, Frozen Shoulder | First Consultation Free',
            'clinic_h1': lambda: '<h1>Knee &amp; Joint Pain Physiotherapy in ' + e(c['short']) + ', Delhi</h1>',
            'clinic_desc': lambda: joint_description(c['short'] + ', Delhi'),
            'clinic_headline': lambda: f'Knee and Joint Pain Physiotherapy in {c["short"]}, Delhi: Arthritis, Frozen Shoulder and Joint Care',
            'cover': lambda: 'Advanced Knee, Shoulder &amp; Joint Rehab',
            'central_title': lambda: 'Physiotherapy for Knee & Joint Pain in Delhi | Arthritis, Frozen Shoulder Treatment Near You | CB Physiotherapy',
            'central_h1': lambda: '<h1 class="serif-line wrap2">Knee &amp; Joint Pain Physiotherapy in Delhi, <em>5 Clinics Near You.</em></h1>',
            'central_desc': lambda: joint_description('Delhi'),
            'central_headline': lambda: 'Knee and Joint Pain Physiotherapy in Delhi: Arthritis, Frozen Shoulder and Joint Care at 5 Clinics',
        }[key]()
    if V['focus'] == 'spine':
        return {
            'clinic_title': lambda: f'Back & Neck Pain Physiotherapy in {c["short"]}, Delhi | Sciatica, Slip Disc | First Consultation Free',
            'clinic_h1': lambda: '<h1>Back &amp; Neck Pain Physiotherapy in ' + e(c['short']) + ', Delhi</h1>',
            'clinic_desc': lambda: spine_description(c['short'] + ', Delhi', 'all' if c.get('decompression') else 'none'),
            'clinic_headline': lambda: f'Back and Neck Pain Physiotherapy in {c["short"]}, Delhi: Sciatica, Slip Disc and Spine Care',
            'cover': lambda: 'Advanced Spine Care for Back &amp; Neck Pain',
            'central_title': lambda: 'Physiotherapy for Back & Neck Pain in Delhi | Sciatica, Slip Disc Treatment Near You | CB Physiotherapy',
            'central_h1': lambda: '<h1 class="serif-line wrap2">Back &amp; Neck Pain Physiotherapy in Delhi, <em>5 Clinics Near You.</em></h1>',
            'central_desc': lambda: spine_description('Delhi', 'some'),
            'central_headline': lambda: 'Back and Neck Pain Physiotherapy in Delhi: Sciatica, Slip Disc and Spine Care at 5 Clinics',
        }[key]()
    return {
        'clinic_title': lambda: c['title'],
        'clinic_h1': lambda: '<h1>Physiotherapy Clinic in ' + e(c['short']) + ', Delhi</h1>',
        'clinic_desc': lambda: meta_description(c['short'] + ', Delhi'),
        'clinic_headline': lambda: 'Physiotherapy Clinic in ' + c['short'] + ', Delhi: Pain Relief and Movement Recovery',
        'cover': lambda: 'Advanced Physio Care for<br>Pain &amp; Movement Recovery',
        'central_title': lambda: 'Delhi\'s Best Physiotherapy Clinics Near You in ' + c + ' | CB Physiotherapy',
        'central_h1': lambda: '<h1 class="serif-line wrap2">Delhi&#8217;s Best Physiotherapy Clinics <em>Near You in&#8230;</em></h1>',
        'central_desc': lambda: meta_description('Delhi'),
        'central_headline': lambda: 'Delhi\'s Best Physiotherapy Clinics Near You in ' + c,
    }[key]()


def other_clinics(c, cs):
    """Clinic pages: links to the other four clinic pages, under the rating."""
    links = ''.join(f'<li><a href="{path(o["slug"])}" data-switch="{o["id"]}">{PIN}{e(o["short"])}</a></li>' for o in cs if o['id'] != c['id'])
    return f'<div class="other-cl"><span>Other clinics</span><ul class="clinic-pills" aria-label="Our other clinics">{links}</ul></div>'


def path(slug):
    return f'/{V["prefix"]}{slug}/'


def page_url(c):
    return SITE + path(c['slug'])


# ---------- shared fragments ----------
def central_cards(d):
    return '\n   '.join(f'<div class="card wide"><img src="{e(m["img"])}" alt="{e(m["name"])}" width="320" height="320" loading="lazy" decoding="async"><b>{e(m["name"])}</b><span>{e(m["role"])}</span><small>{e(m["text"])}</small></div>' for m in d['central_team'])


def review_date(s):
    m = re.match(r'(\d{1,2}) (\w{3}) (\d{4})', s or '')
    if not m:
        return None
    months = {'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6, 'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12}
    return f'{m.group(3)}-{months.get(m.group(2), 1):02d}-{int(m.group(1)):02d}'


def review_ld(rows):
    out = []
    for r in rows[:3]:
        rv = {'@type': 'Review', 'reviewBody': r['text'], 'author': {'@type': 'Person', 'name': r['author']},
              'reviewRating': {'@type': 'Rating', 'ratingValue': 5, 'bestRating': 5}}
        dt = review_date(r.get('date'))
        if dt:
            rv['datePublished'] = dt
        out.append(rv)
    return out


def nearest_text(d, cs):
    where = '; '.join(f"{c['short']} ({c['nearby']})" for c in cs)
    return f'CB Physiotherapy has five physiotherapy clinics in Delhi: {where}. All are open {hours_label(d)}, with the same fees and the same assessment. Choose the one closest to you, or request a call back and we will suggest the nearest clinic.'


def clinic_where_text(d, c):
    return f"{c['full']} is at {c['address']}. Open {hours_label(d)}. Tap Directions for Google Maps, or call {c['phone_display']} and we will guide you."


def clinic_where_faq(faq, d, c):
    faq['mainEntity'].insert(0, {'@type': 'Question', 'name': f"Where is CB Physiotherapy in {c['short']}, Delhi?",
        'acceptedAnswer': {'@type': 'Answer', 'text': clinic_where_text(d, c)}})
    return faq


def nearest_faq(faq, d, cs):
    faq['mainEntity'].insert(0, {'@type': 'Question', 'name': 'Where is the nearest CB Physiotherapy clinic in Delhi?',
        'acceptedAnswer': {'@type': 'Answer', 'text': nearest_text(d, cs)}})
    return faq


def faq_ld(d, place, phone_display, decomp=True):
    return {'@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': f'Do I need a doctor\'s referral for physiotherapy at CB Physiotherapy {place}?',
         'acceptedAnswer': {'@type': 'Answer', 'text': 'No. You can book directly. If you already have a prescription, scans or surgery notes, bring them and your physiotherapist will work from them.'}},
        {'@type': 'Question', 'name': f'Can I get a same-day physiotherapy appointment in {place}?',
         'acceptedAnswer': {'@type': 'Answer', 'text': f'Usually yes. The clinics are open {hours_label(d)}. Call {phone_display} or request a call back and we will give you the next free slot.'}},
        {'@type': 'Question', 'name': 'How many physiotherapy sessions will I need?',
         'acceptedAnswer': {'@type': 'Answer', 'text': 'You get an estimate at the end of the first visit, in your Recovery Plan Report. Most back, neck and joint problems settle in six to ten sessions; post-surgery rehab follows the surgeon\'s timeline.'}},
        {'@type': 'Question', 'name': 'What does the first physiotherapy visit cost?',
         'acceptedAnswer': {'@type': 'Answer', 'text': 'The first visit is an AI-guided assessment and consultation, complimentary for your first consultation (usual price ₹999). Standard sessions are ₹999 and advanced sessions with ' + ('laser, TECAR or robotic spinal decompression' if decomp else 'laser or TECAR') + ' are ₹1,499.'}},
        {'@type': 'Question', 'name': f'Does CB Physiotherapy {place} offer home visits?',
         'acceptedAnswer': {'@type': 'Answer', 'text': 'Yes, for people who cannot travel after surgery or with severe pain. Home visits cost more and have fewer time slots, so mention it when you call.'}},
    ]}


SERVICES = ['Back and neck pain physiotherapy', 'Knee, shoulder and joint pain physiotherapy', 'Post-surgery and sports injury rehabilitation',
            'Robotic spinal decompression', 'Class 4 laser therapy', 'TECAR therapy', 'AI-guided physiotherapy assessment']
OFFERS = [{'@type': 'Offer', 'name': 'AI assessment and consultation, first consultation', 'description': 'Complimentary for the first consultation; usual price ₹999.', 'price': '0', 'priceCurrency': 'INR',
           'itemOffered': {'@type': 'MedicalProcedure', 'name': 'Physiotherapy assessment with Recovery Plan Report'}},
          {'@type': 'Offer', 'name': 'Standard physiotherapy session', 'price': '999', 'priceCurrency': 'INR'},
          {'@type': 'Offer', 'name': 'Advanced physiotherapy session', 'price': '1499', 'priceCurrency': 'INR'}]


ORG_ID = 'https://cbphysiotherapy.in/#organization'
ORG_LD = {'@type': 'MedicalOrganization', '@id': ORG_ID, 'name': 'CB Physiotherapy', 'legalName': 'Curebooth Healthcare Services Pvt. Ltd.',
          'url': 'https://cbphysiotherapy.in/', 'logo': SITE + '/physiotherapy-near-me-delhi/assets/cb-logo-480.webp',
          'medicalSpecialty': 'Physiotherapy', 'sameAs': ['https://cbphysiotherapy.in/']}


def webpage_ld(url, title, description, about_id, image):
    return {'@type': 'WebPage', '@id': url + '#webpage', 'url': url, 'name': title, 'description': description, 'inLanguage': 'en-IN',
            'about': {'@id': about_id}, 'primaryImageOfPage': {'@type': 'ImageObject', 'url': image},
            'breadcrumb': {'@id': url + '#breadcrumb'}, 'isPartOf': {'@type': 'WebSite', 'url': SITE + '/', 'name': 'CB Physiotherapy'}}


def clinic_ld(d, c, with_staff=True):
    lat, lng = c['latlng']
    page = page_url(c)
    node = {
        '@type': ['MedicalClinic', 'Physiotherapy', 'LocalBusiness'], '@id': page + '#clinic', 'name': c['full'], 'url': page,
        'image': [SITE + c['hero']['src']], 'logo': SITE + '/physiotherapy-near-me-delhi/assets/cb-logo-480.webp',
        'telephone': c['tel'], 'priceRange': '₹999 - ₹1,499', 'currenciesAccepted': 'INR', 'paymentAccepted': 'Cash, Card, UPI',
        'medicalSpecialty': 'Physiotherapy',
        'address': {'@type': 'PostalAddress', 'streetAddress': c['address'].rsplit(', New Delhi', 1)[0], 'addressLocality': 'New Delhi',
                    'addressRegion': 'Delhi', 'postalCode': c['postcode'], 'addressCountry': 'IN'},
        'geo': {'@type': 'GeoCoordinates', 'latitude': lat, 'longitude': lng},
        'hasMap': google_url(c), 'sameAs': [c['page'], google_url(c)],
        'openingHoursSpecification': [{'@type': 'OpeningHoursSpecification', 'dayOfWeek': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
                                       'opens': f'{d.get("open_hour", 9):02d}:00', 'closes': f'{d.get("close_hour", 20):02d}:00'},
                                      {'@type': 'OpeningHoursSpecification', 'dayOfWeek': ['Saturday', 'Sunday'],
                                       'opens': f'{d.get("weekend_open_hour", 10):02d}:00', 'closes': f'{d.get("weekend_close_hour", 19):02d}:00'}],
        'areaServed': [{'@type': 'Place', 'name': n + ', Delhi'} for n in [c['short']] + c['near']],
        'aggregateRating': {'@type': 'AggregateRating', 'ratingValue': c['rating'], 'reviewCount': c['count'], 'bestRating': 5},
        'parentOrganization': {'@id': ORG_ID}, 'brand': {'@id': ORG_ID}, 'isAcceptingNewPatients': True,
    }
    if with_staff:
        node['review'] = review_ld(c['reviews'].get('all', []))
        node['employee'] = [{'@type': 'Person', 'name': c['head']['name'], 'jobTitle': f'{c["head"]["role"]}, Physiotherapist', 'url': c['head']['url'],
                             'image': c['head']['img'], 'worksFor': {'@id': page + '#clinic'}}] + \
                           [{'@type': 'Person', 'name': m['name'], 'jobTitle': m['role'], 'url': m['url'], 'image': m['img'], 'worksFor': {'@id': page + '#clinic'}} for m in c['team']]
        node['availableService'] = [{'@type': 'MedicalTherapy', 'name': n} for n in SERVICES if n != 'Robotic spinal decompression' or c.get('decompression')]
        node['makesOffer'] = OFFERS
    return node


# Care-area shortcuts on the hero photo (general pages). Icons: custom back & neck pain
# drawing; leg, running and walk-supported from Healthicons (MIT).
COVER_ICONS = '<nav class="cover-icons" aria-label="Care areas"><a href="#care" data-hero-c="spine" data-icon="spine"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false"><circle cx="11.6" cy="3.6" r="2.5"/><path d="M9.9 6.7h3.4c.9.8 3.3.6 4.4 1.8L17 15c-.4 2.5-1 4.5-1.2 7H8.2C8 19.5 7.4 17.5 7 15L6.3 8.5c1.1-1.2 2.7-1 3.6-1.8z"/><path d="M17.4 8.9 20.3 5.6 14.1 5.2" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M6.6 9.2 5.2 15.4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><rect x="11.15" y="8.2" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><rect x="11.15" y="9.8" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><rect x="11.15" y="11.4" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><rect x="11.15" y="13.0" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><rect x="11.15" y="14.6" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><rect x="11.15" y="16.2" width="1.7" height="0.95" rx=".45" fill="#0f2f26"/><circle cx="12" cy="18.6" r="1.9" fill="#0f2f26"/><circle cx="12" cy="18.6" r=".9" fill="currentColor"/><path d="M5.3 17.3a2.6 2.6 0 0 0 0 3M3.7 16.5a4 4 0 0 0 0 4.6M18.7 17.3a2.6 2.6 0 0 1 0 3M20.3 16.5a4 4 0 0 1 0 4.6" fill="none" stroke-width="1.3" stroke-linecap="round" stroke="currentColor"/></svg><span>Spine</span></a><a href="#care" data-hero-c="joint" data-icon="joints"><svg viewBox="0 0 48 48" fill="currentColor" aria-hidden="true" focusable="false"><path fill="currentColor" d="M22.748 4H21.5a1 1 0 0 0-.975.78l-3.353 14.847A7 7 0 0 0 17 21.17v2.322a7 7 0 0 0 .385 2.29l3.854 11.133L15.814 39H13a1 1 0 0 0-1 1v1a3 3 0 0 0 3 3h3.32a3 3 0 0 0 .536-.048l4.011-.73a3 3 0 0 1 1.878.269l.061.03a3.934 3.934 0 0 0 4.747-6.08l-1.536-1.791l.369-8.115a9 9 0 0 0-1.359-5.178l-.779-1.247a54 54 0 0 0 3.699-4.727c2.143-3.09 4.511-7.254 5.044-11.25A1 1 0 0 0 34 4h-.667l-.529 2c-.717 3.181-2.62 6.531-4.5 9.242a52 52 0 0 1-3.704 4.712l-.31.34l-.014.017l-.004.003c-.311.331-.36.83-.12 1.216l1.18 1.886a7 7 0 0 1 1.056 4.028L26 35.954a1 1 0 0 0 .24.697l1.793 2.092a1.934 1.934 0 0 1-2.333 2.99l-.061-.031a5 5 0 0 0-3.13-.447l-4.012.729q-.088.015-.178.016H15a1 1 0 0 1-1-1h2a1 1 0 0 0 .359-.067l6.5-2.5a1 1 0 0 0 .586-1.26l-4.17-12.047A5 5 0 0 1 19 23.491v-2.322a5 5 0 0 1 .123-1.101z"/></svg><span>Joints</span></a><a href="#care" data-hero-c="rehab" data-icon="injury"><svg viewBox="0 0 48 48" fill="currentColor" aria-hidden="true" focusable="false"><g fill="currentColor"><path d="M30.5 13a4.5 4.5 0 1 0 0-9a4.5 4.5 0 0 0 0 9m-9.04 4.282c-1.247.31-2.098.776-2.785 1.354c-1.03.868-1.862 2.12-2.986 4.088a2 2 0 1 1-3.473-1.985c1.119-1.957 2.25-3.788 3.883-5.162c1.704-1.436 3.79-2.248 6.603-2.561c1.176-.13 2.47-.104 3.683.437c1.273.569 2.203 1.588 2.837 2.95c.854 1.833 1.489 2.924 1.997 3.557c.245.303.416.444.513.507c.077.05.11.054.122.056h.001c.087.01.369 0 1.197-.367c.361-.16.755-.352 1.237-.587l.115-.056a54 54 0 0 1 1.784-.84a2 2 0 0 1 1.625 3.655a49 49 0 0 0-1.653.779l-.131.064c-.461.225-.925.452-1.36.644c-.9.398-2.05.83-3.297.679c-1.316-.16-2.33-.903-3.165-1.9l-2.733 5.273l3.78 4.918c.225.294.364.644.403 1.012l.832 7.996a2 2 0 1 1-3.978.414l-.774-7.433l-2.296-2.988l-.02.037l-.084-.172l-4.242-5.52a2 2 0 0 1-.282-1.934z"/><path d="m18.432 29.007l-1.472 3.96l-5.8-.46a2 2 0 1 0-.318 3.987l7.308.58a2 2 0 0 0 2.033-1.296l1.125-3.028z"/></g></svg><span>Injury</span></a><a href="#care" data-hero-c="rehab" data-icon="surgery"><svg viewBox="0 0 48 48" fill="currentColor" aria-hidden="true" focusable="false"><path fill="currentColor" fill-rule="evenodd" d="M28.425 9.6a3.6 3.6 0 1 1-7.2 0a3.6 3.6 0 0 1 7.2 0M38 28H23.752l4.486 4.426a2 2 0 0 1 .43.628l2.667 6.15a2 2 0 0 1-3.67 1.592L25.152 35l-7.095-7H10a2 2 0 0 0-2 2v12H6V30a4 4 0 0 1 4-4h5.964c-.749-2.522-.474-5.128.117-7.144c.317-1.081.745-2.066 1.224-2.852a6.6 6.6 0 0 1 .818-1.092c.283-.299.71-.675 1.28-.887c1.242-.461 2.544-.426 3.705.174c1.113.576 1.897 1.565 2.405 2.656q.314.674.584 1.263v.001c.44.95.807 1.748 1.16 2.45c.496.986.888 1.624 1.268 2.066c.347.405.686.647 1.118.816c.47.184 1.146.317 2.217.349a2 2 0 0 1 1.93 2.2H38a4 4 0 0 1 4 4v12h-2V30a2 2 0 0 0-2-2m-13.637-4.373L23.848 26h2.392a7.4 7.4 0 0 1-.75-.76a11 11 0 0 1-1.127-1.613m-7.877 6.147l3.3 3.165l-1.247 4.21q-.076.258-.218.486l-2.122 3.42a2 2 0 0 1-3.399-2.11l1.98-3.19l1.342-4.528z" clip-rule="evenodd"/></svg><span>Surgery</span></a></nav>'


def fill(repl, out_path, label):
    out = TEMPLATE.replace('{{COVER_CLASS}}', '')
    repl = dict(repl, COVER_CAPTION=COVER_ICONS if not V['focus'] else '<span class="title">' + repl['COVER_TITLE'] + '</span>')
    mode = 'central' if label.startswith('central') or 'clinic=' not in label else 'clinic'
    out = re.sub(r'<!--C:(\w+)-->(.*?)<!--/C-->', lambda m: m.group(2) if m.group(1) == mode else '', out, flags=re.S)
    for k, v in repl.items():
        out = out.replace('{{' + k + '}}', v)
    out = out.replace('href="#clinics" target="_blank" rel="noopener"', 'href="#clinics"')
    left = re.findall(r'\{\{[A-Z_]+\}\}', out)
    if left:
        raise SystemExit(f'unfilled placeholders for {label}: {sorted(set(left))}')
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(out)
    print(f'wrote {os.path.relpath(out_path, ROOT)} ({label}, {len(out)//1024} KB)')


def common(d, hero, data, lat, lng):
    srcset_attr = f' srcset="{e(hero["srcset"])}" sizes="(max-width:720px) 100vw, 680px"' if hero.get('srcset') else ''
    preload = f' imagesrcset="{e(hero["srcset"])}" imagesizes="(max-width:720px) 100vw, 680px"' if hero.get('srcset') else ''
    return {
        'HERO_SRC': hero['src'], 'HERO_SRCSET_ATTR': srcset_attr, 'HERO_PRELOAD': preload, 'HERO_W': str(hero.get('w', 800)), 'HERO_H': str(hero.get('h', 600)),
        'HERO_CLASS': 'portrait' if hero.get('h', 0) > hero.get('w', 1) else '', 'LAT': str(lat), 'LNG': str(lng), 'HOURS': hours_label(d),
        'CENTRAL_CARDS': central_cards(d), 'DATA': json.dumps(data, ensure_ascii=False).replace('</', '<\\/'), 'ANALYTICS_V': ANALYTICS_V,
    }


# ---------- clinic pages ----------
def write_redirect(old_slug, new_slug):
    """Old clinic address (before the -delhi suffix): forward visitors, keeping gclid and other parameters."""
    to = path(new_slug)
    html = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex, follow">'
            f'<link rel="canonical" href="{SITE}{to}"><title>CB Physiotherapy</title>'
            f'<script>location.replace({json.dumps(to)}+location.search+location.hash);</script>'
            f'<noscript><meta http-equiv="refresh" content="0;url={to}"></noscript></head>'
            f'<body><p><a href="{to}">Continue to CB Physiotherapy</a></p></body></html>\n')
    out = os.path.join(ROOT, V['prefix'] + old_slug, 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write(html)


def meta_description(place):
    return (f'Get Best Physiotherapy in {place} for Back or Neck Pain (slip disc, sciatica, stiffness), Knee or Joint Pain '
            '(knee, shoulder, arthritis), Injury or Surgery Rehab (ACL, fracture, joint replacement) and Nerve, Heel or Posture Problems. '
            'First consultation free.')


def build_clinic(d, c):
    lat, lng = c['latlng']
    page = page_url(c)
    h = c['head']
    team_section = (
        f'<h2>Your care team at {e(c["short"])}</h2>'
        f'<div class="lead"><img src="{e(h["img"])}" alt="{e(h["name"])}" width="600" height="692" loading="lazy" decoding="async">'
        f'<div><h3>{e(h["name"])}</h3><p class="role">{e(h["role"])} at {e(c["short"])}. Oversees every treatment plan here, whichever physiotherapist you see.</p>'
        f'<ul class="creds">{"".join(f"<li>{e(x)}</li>" for x in h["creds"])}</ul><p class="doc-note" id="doc-note"></p>'
        f'<a href="{e(h["url"])}" target="_blank" rel="noopener" class="small muted">Full profile</a></div></div>'
        f'<p class="sub-line">Treating physiotherapists at {e(c["short"])}</p>'
        f'<div class="slider" aria-label="{e(c["short"])} physiotherapists">' +
        ''.join(f'<a class="card" href="{e(m["url"])}" target="_blank" rel="noopener"><img src="{e(m["img"])}" alt="{e(m["name"])}" width="320" height="320" loading="lazy" decoding="async"><b>{e(m["name"])}</b><span>{e(m["role"])}</span><small>{e(m["expertise"])}</small></a>' for m in c['team']) +
        '</div>')
    near = c['near']
    here_text = f'{e(c["nearby"])}. The clinic is {e(c["landmark"].split(" · ")[0].lower())}, and serves {e(", ".join(near[:-1]))} and {e(near[-1])}.'
    bbox = f'{lng - 0.0068:.4f}%2C{lat - 0.0045:.4f}%2C{lng + 0.0068:.4f}%2C{lat + 0.0045:.4f}'
    metro = f'<p class="small muted">Nearest metro: {e(c["metro"])}.</p>' if c.get('metro') else ''
    here_section = (
        f'<h2>Getting here</h2><p>{here_text}</p><div class="here">'
        f'<p class="addr"><b>{e(c["full"])}</b><br>{e(c["address"])}<br>Open {hours_label(d)}. Phone <a href="tel:{c["tel"]}" data-call="{c["id"]}">{c["phone_display"]}</a>.</p>'
        f'<div class="map"><iframe title="Map of {e(c["full"])}" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&layer=mapnik&marker={lat}%2C{lng}"></iframe><a class="map-go" href="{maps_url(c)}" target="_blank" rel="noopener" data-map="{c["id"]}" aria-label="Open {e(c["full"])} in Google Maps"><span>Open in Google Maps</span></a></div>'
        f'<p class="small muted">Also serving</p><ul class="near">{"".join(f"<li>{e(n)}</li>" for n in near)}</ul>{metro}'
        f'<a class="btn quiet" href="{maps_url(c)}" target="_blank" rel="noopener" data-map="{c["id"]}">{PIN}Open in Google Maps</a></div>')
    others = ''.join(f'<a href="{path(o["slug"])}">{e(o["short"])}</a>' for o in d['clinics'] if o['id'] != c['id']) + f'<a href="{path("delhi")}?r=all">All five clinics</a>'
    data = {'mode': 'clinic', 'id': c['id'], 'short': c['short'], 'full': c['full'], 'wa_name': c['full'], 'at': 'at ' + c['short'], 'rv_at': c['short'],
            'tel': c['tel'], 'phone_display': c['phone_display'], 'whatsapp': d['whatsapp'], 'rating': c['rating'], 'count_fmt': fmt_count(c['count']),
            'open_hour': d.get('open_hour', 9), 'close_hour': d.get('close_hour', 20), 'open_label': open_label(d), 'close_label': close_label(d), **week_hours(d), 'reviews': c['reviews'], 'clinic_names': {}, 'decomp': bool(c.get('decompression')), 'focus': V['focus'], 'central': path('delhi')}
    ld = {'@context': 'https://schema.org', '@graph': [ORG_LD, dict(webpage_ld(page_url(c), T('clinic_title', c), T('clinic_desc', c), page_url(c) + '#clinic', SITE + c['hero']['src']), headline=T('clinic_headline', c)), clinic_ld(d, c), clinic_where_faq(faq_ld(d, c['short'], c['phone_display'], bool(c.get('decompression'))), d, c),
          {'@type': 'BreadcrumbList', '@id': page_url(c) + '#breadcrumb', 'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'CB Physiotherapy Delhi', 'item': SITE + path('delhi')},
                                                           {'@type': 'ListItem', 'position': 2, 'name': c['full'], 'item': page}]}]}
    data['cond'] = {'rules': ROUTING['conditions'], 'priority': ROUTING.get('condition_priority', ['rehab', 'spine', 'joint', 'other'])}
    repl = common(d, c['hero'], data, lat, lng)
    repl.update({
        'HEAD_SCRIPT': '', 'TOP_STRIP': '', 'ROBOTS': 'noindex, follow', 'PLACENAME': e(c['short'] + ', New Delhi'), 'AREA_META': c['id'],
        'TITLE': e(T('clinic_title', c)), 'DESCRIPTION': e(T('clinic_desc', c)), 'CARE_HEADING': 'Get Best Physiotherapy in ' + e(c['short']) + ' for&#8230;', 'CANONICAL': page, 'OG_IMAGE': SITE + c['hero']['src'],
        'FULL': e(c['full']), 'CALL_CONFIG': call_config(c.get('ads_call_label'), c['phone_display']), 'COVER_BLOCK': '<p class="title eyebrow"><span>Delhi&#8217;s Trusted Physio Network</span><b><i aria-hidden="true"></i>' + e(c['short']) + '</b></p>', 'COVER_TAG': '', 'H1': T('clinic_h1', c), 'COVER_TITLE': T('cover'), 'NEAREST_Q': f"Where is the clinic in {e(c['short'])}?", 'NEAREST_TEXT': e(clinic_where_text(d, c)), 'SHORT': e(c['short']), 'ID': c['id'], 'TEL': c['tel'], 'PHONE_DISPLAY': c['phone_display'],
        'PLACE_LINE': f'<p class="where"><a href="{maps_url(c)}" target="_blank" rel="noopener" data-map="{c["id"]}">{PIN}<b>{e(c.get("hero_where", c["where"]))}</b><span>Directions</span></a></p>',
        'OTHER_CLINICS': other_clinics(c, d['clinics']), 'RATING': str(c['rating']), 'COUNT_FMT': fmt_count(c['count']), 'RATING_SUFFIX': '', 'COVER_BADGE': '', 'GOOGLE_URL': google_url(c),
        'TEAM_SECTION': team_section, 'REVIEWS_SUB': f'From the clinic\'s patient reviews. <a href="{google_url(c)}" target="_blank" rel="noopener" data-reviews>Read all {fmt_count(c["count"])} on Google</a>.',
        'HERE_SECTION': here_section, 'OTHERS_BLOCK': f'<p class="sub-line">Other CB Physiotherapy clinics in Delhi</p><div class="others">{others}</div>',
        'FOOTER_LINE': f'<b>{e(c["full"])}</b>, {e(c["address"])}. Open {hours_label(d)}. Phone <a href="tel:{c["tel"]}">{c["phone_display"]}</a>. Central line <a href="tel:{CENTRAL_TEL}">{CENTRAL_DISPLAY}</a>. One of five CB Physiotherapy clinics in Delhi. <a href="{e(c["page"])}" rel="noopener">Clinic profile on cbphysiotherapy.in</a>.',
        'CLINIC_FIELD': '', 'SOURCE': f'google-ads-{c["id"]}-landing', 'JSONLD': json.dumps(ld, ensure_ascii=False, separators=(',', ':')),
    })
    fill(repl, os.path.join(ROOT, V['prefix'] + c['slug'], 'index.html'), f'clinic={c["id"]}')
    if c['slug'].endswith('-delhi'):
        write_redirect(c['slug'][:-len('-delhi')], c['slug'])


# ---------- central Delhi page ----------
def call_config(label, display):
    """Google Ads website-call tracking: one conversion action per phone number, because each action
    forwards to a single destination. Pages without a label emit nothing, so no clinic's calls ever
    route to another clinic's line."""
    if not label:
        return ''
    return "gtag('config','AW-339021647/%s',{phone_conversion_number:'%s'});" % (label, display)


def routing_script(d):
    geo = {}
    for cid, ids in GEO['clinics'].items():
        for gid in ids:
            geo[gid] = cid
    slugs = {c['id']: c['slug'] for c in d['clinics']}
    # Location headline test: only PIN codes and named neighbourhoods count as a sure location.
    # Sub-districts and districts in geo-clinics.json (labelled "(sub-district)" / "(district)") are too wide.
    precise = {gid: 1 for cid, ids in GEO['clinics'].items() for gid, label in ids.items() if not re.search(r'\((sub-)?district\)', label, re.I)}
    rules = {'clinics': ROUTING['clinics'], 'far': ROUTING['far_locations'], 'generic': ROUTING['generic_locations'], 'other': ROUTING.get('other_delhi', []), 'geo': geo, 'precise': precise, 'slugs': slugs, 'auto': ROUTING.get('auto_handover', True), 'prefix': '/' + V['prefix']}
    js = """<script>(function(){try{
var R=%s;var q=new URLSearchParams(location.search);if(q.get('r')==='all')return;
var off=false;try{off=sessionStorage.getItem('cb_geo_off')==='1';}catch(_){}
var words=function(s){return ' '+String(s||'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()+' ';};
var has=function(t,p){return t.indexOf(' '+p.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim()+' ')>=0;};
var longest=function(t,list){var b='';for(var i=0;i<list.length;i++){if(has(t,list[i])&&list[i].length>b.length)b=list[i];}return b;};
var kw=q.get('utm_term')||q.get('kw')||'';if(/^\\{.*\\}$/.test(kw))kw='';var area=q.get('area')||'';var t=words(kw+' '+area.replace(/-/g,' '));
var clinic='',best='';for(var id in R.clinics){var m=longest(t,R.clinics[id]);if(m&&m.length>best.length){best=m;clinic=id;}}
var far=longest(t,R.far),gen=longest(t,R.generic),oth=longest(t,R.other);
var cls=clinic?'locality':far?'far':oth?'other-delhi':gen?'generic':(kw?'neutral':'none');
var dec='',slug='';
if(clinic){slug=R.slugs[clinic];dec=area&&!kw?'area':'keyword';}
else if(cls==='far'||cls==='other-delhi'){}
else if(!off&&R.geo[q.get('loc')||'']){slug=R.slugs[R.geo[q.get('loc')]];dec='geo';}
window.__cbr={kw_class:cls,decision:(cls==='generic'||cls==='far'||cls==='other-delhi')?cls:'none',would:dec,would_clinic:clinic||(dec==='geo'?R.geo[q.get('loc')]:'')};
var L=q.get('loc')||'',LI=q.get('loci')||'';if(/^\\{.*\\}$/.test(LI))LI='';
if(!off&&R.precise[L]){var pc=R.geo[L];var ok=!LI||LI===L||R.geo[LI]===pc;if(cls==='far'||cls==='other-delhi'||(cls==='locality'&&clinic!==pc))ok=false;
if(ok){var pv=q.get('lh'),arm='';if(pv==='a'||pv==='b'){window.__cbr.lh={clinic:pc,arm:pv,show:pv==='b',preview:1};}else{window.__cbr.lh={clinic:pc,arm:'b',show:true,full:1};}}}
if(!window.__cbr.lh&&cls!=='locality'&&has(t,'south delhi')&&!has(t,'south west delhi')){var sp=q.get('sd'),sa='';if(sp==='a'||sp==='b'){window.__cbr.sd={arm:sp,show:sp==='b',preview:1};}else{try{sa=sessionStorage.getItem('cb_sd')||'';}catch(_){}if(sa!=='a'&&sa!=='b'){sa=Math.random()<0.5?'a':'b';try{sessionStorage.setItem('cb_sd',sa);}catch(_){}}window.__cbr.sd={arm:sa,show:sa==='b'};}}
if(!slug||!R.auto)return;q.delete('area');q.set('r',dec);q.set('rk',cls);
location.replace(R.prefix+slug+'/?'+q.toString()+location.hash);
}catch(e){}})();</script>
"""
    return js % json.dumps(rules, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


def places(cs):
    return ', '.join(c['short'] for c in cs[:-1]) + ' & ' + cs[-1]['short']


def build_central(d):
    cs = d['clinics']
    total = sum(c['count'] for c in cs)
    rating = round(sum(c['rating'] * c['count'] for c in cs) / total, 1)
    lat = sum(c['latlng'][0] for c in cs) / len(cs)
    lng = sum(c['latlng'][1] for c in cs) / len(cs)
    hero = {'src': '/physiotherapy-near-me-delhi/assets/reception-800.webp', 'srcset': '/physiotherapy-near-me-delhi/assets/reception-560.webp 560w, /physiotherapy-near-me-delhi/assets/reception-800.webp 800w, /physiotherapy-near-me-delhi/assets/reception-1200.webp 1200w', 'w': 1200, 'h': 675}
    page = SITE + path('delhi')
    # Delhi-wide reviews: the strongest from different clinics for each area
    reviews = {}
    for area in ['all', 'spine', 'joint', 'rehab', 'ortho']:
        rows = []
        for c in cs:
            if c['reviews'].get(area):
                r = dict(c['reviews'][area][0])
                r['author'] = f'{r["author"]} ({c["short"]})'
                rows.append(r)
        rows.sort(key=lambda r: -len(r['text']))
        reviews[area] = rows[:3]
    heads = ''.join(f'<a class="card" href="{path(c["slug"])}" data-book data-clinic="{c["id"]}" data-place="team_card"><img src="{e(c["head"]["img"])}" alt="{e(c["head"]["name"])}" width="320" height="320" loading="lazy" decoding="async"><b>{e(c["head"]["name"])}</b><span>{e(c["head"]["role"])}, {e(c["short"])}</span><small>{e(", ".join(c["head"]["creds"][:2]))}</small></a>' for c in cs)
    team_section = (f'<h2>Clinic heads across Delhi</h2><p class="muted" style="margin-top:6px">Each clinic is led by a senior physiotherapist who oversees every treatment plan there, whichever physiotherapist you see. Tap a clinic to book there.</p>'
                    f'<div class="slider" aria-label="Clinic heads">{heads}</div><p class="doc-note sr" id="doc-note"></p>')
    cards = ''.join(
        f'<div class="cl"><h3>{e(c["short"])}</h3><span class="pg"><a href="{path(c["slug"])}" data-book data-clinic="{c["id"]}" data-place="clinic_list">Book here</a></span>'
        f'<p class="w">{e(c["where"])}. {e(c["nearby"])}. Also serving {e(", ".join(c["near"][:3]))}.</p>'
        f'<div class="acts"><a class="call" href="tel:{c["tel"]}" data-call="{c["id"]}">{PHONE}Call {c["phone_display"]}</a><a href="{maps_url(c)}" target="_blank" rel="noopener" data-map="{c["id"]}">{PIN}Directions</a><a href="{google_url(c)}" target="_blank" rel="noopener" data-reviews>★ {c["rating"]} · {fmt_count(c["count"])}</a></div></div>'
        for c in cs)
    legend = ''.join(f'<button type="button" data-id="{c["id"]}" aria-pressed="false"><b>{i+1}</b>{e(c["short"])}</button>' for i, c in enumerate(cs))
    ccards = ''.join(
        f'<article class="cc" data-id="{c["id"]}" id="clinic-{c["id"]}"><img src="{e(c["hero"]["src"] if c["hero"].get("srcset") else "/physiotherapy-near-me-delhi/assets/clinics/" + c["id"] + ".webp")}" alt="Inside {e(c["full"])}" width="600" height="375" loading="lazy" decoding="async">'
        f'<div class="body"><h3>{i+1}. {e(c["short"])}<small>★ {c["rating"]} · {fmt_count(c["count"])}</small></h3>'
        f'<a class="w addr-link" href="{maps_url(c)}" target="_blank" rel="noopener" data-map="{c["id"]}">{PIN}<span>{e(c["where"])}. {e(c["nearby"])}.</span></a><p class="w">Open {hours_label(d)}. <a href="{path(c["slug"])}" data-book data-clinic="{c["id"]}" data-place="clinic_card">Book at this clinic</a></p>'
        f'<div class="acts one"><a class="call" href="tel:{c["tel"]}" data-call="{c["id"]}">{PHONE}Call to Book Now</a></div></div></article>'
        for i, c in enumerate(cs))
    here_section = (f'<h2>Five clinics across Delhi</h2><p>All open {hours_label(d)}, with the same fees, the same assessment and the same central monitoring. Not sure which is closest? Call <a href="tel:{CENTRAL_TEL}">{CENTRAL_DISPLAY}</a> and we will tell you.</p>'
                    f'<div class="cmap" id="clinic-map"><div class="ph">Map loads as you scroll</div></div><div class="legend" aria-label="Clinics on the map">{legend}</div>'
                    f'<div class="ccar" aria-label="Our clinics">{ccards}</div>')
    # Clinic buttons live inside the H1 as visible links, so the heading reads "...Near You in Saket, Greater Kailash, ..." to search engines
    pills = '<ul class="clinic-pills" aria-label="Our clinics">' + ''.join(f'<li><a href="{path(c["slug"])}" data-book data-clinic="{c["id"]}" data-place="h1_pill">{e(c["short"])}</a></li>' for c in cs) + '</ul>'
    clinic_field = ('<div class="field"><label>Which clinic?</label><div class="pick clinics" role="group" aria-label="Clinic">' +
                    ''.join(f'<button type="button" data-clinic="{c["id"]}" aria-pressed="false">{e(c["short"])}</button>' for c in cs) +
                    '<button type="button" data-clinic="help" aria-pressed="false">Nearest to me</button></div></div>\n  ')
    data = {'mode': 'central', 'id': 'delhi', 'short': 'Delhi', 'full': 'CB Physiotherapy, Delhi', 'wa_name': 'CB Physiotherapy in Delhi', 'at': 'across our five Delhi clinics', 'rv_at': 'our Delhi clinics',
            'tel': CENTRAL_TEL, 'phone_display': CENTRAL_DISPLAY, 'whatsapp': d['whatsapp'], 'rating': rating, 'count_fmt': fmt_count(total),
            'open_hour': d.get('open_hour', 9), 'close_hour': d.get('close_hour', 20), 'open_label': open_label(d), 'close_label': close_label(d), **week_hours(d), 'reviews': reviews,
            'clinic_names': {c['id']: c['short'] for c in cs},
            'slug_ids': {c['slug']: c['id'] for c in cs},
            'clinics': [{'id': c['id'], 'short': c['short'], 'full': c['full'], 'where': c['where'], 'hero_where': c.get('hero_where', c['where']), 'latlng': c['latlng'], 'maps': maps_url(c), 'google': google_url(c), 'rating': c['rating'], 'count_fmt': fmt_count(c['count'])} for c in cs],
            'focus': V['focus'], 'central': path('delhi')}
    org = {'@type': 'MedicalOrganization', '@id': page + '#org', 'name': 'CB Physiotherapy Delhi', 'url': page, 'logo': SITE + '/physiotherapy-near-me-delhi/assets/cb-logo-480.webp',
           'telephone': CENTRAL_TEL, 'medicalSpecialty': 'Physiotherapy', 'areaServed': {'@type': 'City', 'name': 'Delhi'},
           'availableService': [{'@type': 'MedicalTherapy', 'name': n} for n in SERVICES],
           'aggregateRating': {'@type': 'AggregateRating', 'ratingValue': rating, 'reviewCount': total, 'bestRating': 5},
           'department': [{'@id': page_url(c) + '#clinic'} for c in cs], 'parentOrganization': {'@id': ORG_ID}, 'sameAs': ['https://cbphysiotherapy.in/']}
    headline = T('central_headline', places(cs)) or '5 Physiotherapy Clinics in Delhi, One Standard of Care: ' + ', '.join(c['short'] for c in cs[:-1]) + ' and ' + cs[-1]['short']
    wp = webpage_ld(page, T('central_title', places(cs)), T('central_desc'), page + '#org', SITE + hero['src']); wp['headline'] = headline; wp.pop('breadcrumb', None)
    ld = {'@context': 'https://schema.org', '@graph': [ORG_LD, wp, org] + [clinic_ld(d, c, with_staff=False) for c in cs] + [nearest_faq(faq_ld(d, 'Delhi', CENTRAL_DISPLAY), d, cs)]}
    data['cond'] = {'rules': ROUTING['conditions'], 'priority': ROUTING.get('condition_priority', ['rehab', 'spine', 'joint', 'other'])}
    repl = common(d, hero, data, round(lat, 5), round(lng, 5))
    repl.update({
        'HEAD_SCRIPT': routing_script(d), 'TOP_STRIP': '', 'ROBOTS': 'noindex, follow', 'PLACENAME': 'New Delhi', 'AREA_META': 'delhi',
        'TITLE': e(T('central_title', places(cs))), 'NEAREST_Q': 'Which clinic is nearest to me?', 'COVER_TITLE': T('cover'), 'NEAREST_TEXT': e(nearest_text(d, cs)), 'DESCRIPTION': e(T('central_desc')), 'CARE_HEADING': 'Get Best Physiotherapy in Delhi for&#8230;',
        'CANONICAL': page, 'OG_IMAGE': SITE + hero['src'], 'FULL': 'CB Physiotherapy Clinics, Delhi', 'CALL_CONFIG': call_config(d.get('central_ads_call_label'), CENTRAL_DISPLAY), 'COVER_BLOCK': '<p class="title eyebrow"><span>Delhi&#8217;s Trusted Physio Network</span><b><i aria-hidden="true"></i>5+ Clinics</b></p>', 'COVER_TAG': '', 'H1': T('central_h1'), 'SHORT': 'Delhi', 'ID': 'delhi', 'TEL': CENTRAL_TEL, 'PHONE_DISPLAY': CENTRAL_DISPLAY,
        'PLACE_LINE': pills,
        'OTHER_CLINICS': '', 'RATING': str(rating), 'COUNT_FMT': fmt_count(total), 'RATING_SUFFIX': ', 5 clinics', 'COVER_BADGE': '<span class="cl5">' + PIN + '5 Delhi Clinics</span>', 'GOOGLE_URL': '#clinics',
        'TEAM_SECTION': team_section, 'REVIEWS_SUB': 'From patient reviews published for each clinic. Ratings and all reviews are on each clinic\'s Google profile below.',
        'HERE_SECTION': here_section, 'OTHERS_BLOCK': '', 'CLINIC_FIELD': clinic_field, 'SOURCE': 'google-ads-delhi-landing',
        'FOOTER_LINE': f'<b>CB Physiotherapy, Delhi</b>. Five clinics: ' + ', '.join(f'<a href="{path(c["slug"])}" data-book data-clinic="{c["id"]}" data-place="footer">{e(c["short"])}</a>' for c in cs) + f'. Open {hours_label(d)}. Central line <a href="tel:{CENTRAL_TEL}">{CENTRAL_DISPLAY}</a>. <a href="https://cbphysiotherapy.in/" rel="noopener">cbphysiotherapy.in</a>.',
        'JSONLD': json.dumps(ld, ensure_ascii=False, separators=(',', ':')),
    })
    out = os.path.join(ROOT, V['prefix'] + 'delhi', 'index.html')
    fill(repl, out, 'central')
    if V.get('alias'):
        fill(repl, os.path.join(ROOT, V['alias'], 'index.html'), 'central (ad address)')


for _name in ('general', 'spine', 'knee'):
    V = VARIANTS[_name]
    for clinic in DATA['clinics']:
        build_clinic(DATA, clinic)
    build_central(DATA)
