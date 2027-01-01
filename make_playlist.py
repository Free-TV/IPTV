#!/usr/bin/python3
"""Generate M3U playlists from the markdown channel lists in lists/.

The `x-tvg-url` header of each playlist is built from the EPG ids the playlist
actually uses, not from every feed in epglist.txt. The combined playlist gets the
single combined feed, and a per-country playlist gets the feeds its own `EPG id`
column points at. A player that only reads the first entry of a comma-separated
`x-tvg-url` used to end up on the Albanian feed for every channel, and a player
that reads all of them downloaded every feed for a one-country playlist.
"""

import re
from pathlib import Path

COUNTRY_CODES = {
    "albania": "AL",
    "andorra": "AD",
    "argentina": "AR",
    "armenia": "AM",
    "australia": "AU",
    "austria": "AT",
    "azerbaijan": "AZ",
    "belarus": "BY",
    "belgium": "BE",
    "bosnia_and_herzegovina": "BA",
    "brazil": "BR",
    "bulgaria": "BG",
    "canada": "CA",
    "chad": "TD",
    "chile": "CL",
    "china": "CN",
    "costa_rica": "CR",
    "croatia": "HR",
    "cyprus": "CY",
    "czech_republic": "CZ",
    "denmark": "DK",
    "dominican_republic": "DO",
    "egypt": "EG",
    "estonia": "EE",
    "faroe_islands": "FO",
    "finland": "FI",
    "france": "FR",
    "georgia": "GE",
    "germany": "DE",
    "greece": "GR",
    "greenland": "GL",
    "hong_kong": "HK",
    "hongkong": "HK",
    "hungary": "HU",
    "iceland": "IS",
    "india": "IN",
    "indonesia": "ID",
    "iran": "IR",
    "iraq": "IQ",
    "ireland": "IE",
    "israel": "IL",
    "italy": "IT",
    "japan": "JP",
    "kazakhstan": "KZ",
    "kenya": "KE",
    "korea": "KR",
    "kosovo": "XK",
    "latvia": "LV",
    "lithuania": "LT",
    "luxembourg": "LU",
    "macau": "MO",
    "malta": "MT",
    "mexico": "MX",
    "moldova": "MD",
    "monaco": "MC",
    "mongolia": "MN",
    "montenegro": "ME",
    "netherlands": "NL",
    "nigeria": "NG",
    "north_korea": "KP",
    "north_macedonia": "MK",
    "norway": "NO",
    "paraguay": "PY",
    "peru": "PE",
    "poland": "PL",
    "portugal": "PT",
    "qatar": "QA",
    "romania": "RO",
    "russia": "RU",
    "san_marino": "SM",
    "saudi_arabia": "SA",
    "serbia": "RS",
    "slovakia": "SK",
    "slovenia": "SI",
    "somalia": "SO",
    "spain": "ES",
    "spain_vod": "ES",
    "sweden": "SE",
    "switzerland": "CH",
    "taiwan": "TW",
    "trinidad": "TT",
    "turkey": "TR",
    "turkmenistan": "TM",
    "uk": "GB",
    "ukraine": "UA",
    "united_arab_emirates": "AE",
    "usa": "US",
    "usa_vod": "US",
    "venezuela": "VE",
}


class Channel:  # pylint: disable=too-few-public-methods,too-many-instance-attributes
    """A single channel entry parsed from a markdown list line."""

    def __init__(self, group, md_line, country_code=""):
        self.group = group.replace('"', '')
        self.country_code = country_code
        md_line = md_line.strip()
        parts = md_line.split("|")
        self.number = parts[1].strip().replace('"', '')
        self.name = parts[2].strip().replace('"', '')
        self.url = parts[3].strip()
        self.url = self.url[self.url.find("(")+1:self.url.rfind(")")]
        self.logo = parts[4].strip()
        self.logo = self.logo[self.logo.find('src="')+5:self.logo.rfind('"')].replace('"', '')

        self.chno = self.number if self.number and self.number != "0" else None

        if len(parts) > 6:
            self.epg = parts[5].strip().replace('"', '')
        else:
            self.epg = None

    def to_m3u_line(self):
        """Render this channel as a #EXTINF entry followed by its URL."""
        country = f' tvg-country="{self.country_code}"' if self.country_code else ""
        chno = f' tvg-chno="{self.chno}"' if self.chno else ""
        epg = f' tvg-id="{self.epg}"' if self.epg else ""
        # Strip trailing in-list markers (Ⓖ/Ⓢ/Ⓨ/...) from tvg-name so EPG
        # matching isn't broken by a symbol meant for human readers.
        tvg_name = re.sub(r'\s*[Ⓐ-ⓩ]+\s*$', '', self.name)
        return (
            f'#EXTINF:-1 tvg-name="{tvg_name}" tvg-logo="{self.logo}"{epg}{chno}{country}'
            f' group-title="{self.group}",{self.name}\n{self.url}'
        )


# epglist.txt names its feeds after the country or provider they cover:
# epg_ripper_IT1.xml.gz covers Italy, epg_ripper_ALL_SOURCES1.xml.gz covers everything.
EPG_FEED_RE = re.compile(r'^epg_ripper_([A-Za-z0-9_]+?)(?:\d+)?$')
EPG_COMBINED_CODE = "ALL_SOURCES"


def epg_feed_code(url):
    """Return the code an epglist.txt entry is named after, e.g. 'IT' for epg_ripper_IT1.xml.gz."""
    name = url.rstrip('/').rsplit('/', 1)[-1]
    for extension in ('.xml.gz', '.xml', '.gz'):
        if name.endswith(extension):
            name = name[:-len(extension)]
            break
    match = EPG_FEED_RE.match(name)
    return (match.group(1) if match else name).upper()


def epg_id_suffix(epg_id):
    """Return the country or source suffix of an EPG id, e.g. 'IT' for Rai1.it."""
    if not epg_id or '.' not in epg_id:
        return ""
    return re.sub(r'[^A-Za-z]', '', epg_id.rsplit('.', 1)[-1]).upper()


def epg_feeds_for(epg_ids, epg_urls):
    """Return the feeds one playlist should advertise, in epglist.txt order.

    A feed is picked when the EPG ids the playlist uses name it through their
    suffix. The combined feed is appended after those, so a channel whose id no
    country feed carries still resolves: in this repository most ids have no feed
    of their own, and a few of the country feeds in epglist.txt are already gone
    from the server. Country feeds come first because a player that reads only the
    first entry should get the small feed for its own channels, not a 200 MB one.
    """
    needed = {epg_id_suffix(epg_id) for epg_id in epg_ids}
    needed.discard("")
    selected = []
    combined = []
    for url in epg_urls:
        code = epg_feed_code(url)
        if code == EPG_COMBINED_CODE:
            combined.append(url)
        elif code in needed:
            selected.append(url)
    return selected + combined


def format_header(epg_feeds):
    """Render the #EXTM3U line, omitting x-tvg-url when there is no feed to point at."""
    if not epg_feeds:
        return "#EXTM3U\n"
    joined = ", ".join(epg_feeds)
    return f'#EXTM3U x-tvg-url="{joined}"\n'


def read_channels(markup_path, country_code):
    """Parse the CHANNEL rows of one lists/*.md file, keeping the heading as the group."""
    group = markup_path.stem.replace("_", " ").title()
    channels = []
    with open(markup_path, encoding='utf-8') as markup_file:
        for line in markup_file:
            if "<h1>" in line.lower() and "</h1>" in line.lower():
                group = re.sub('<[^<>]+>', '', line.strip())
            if "[>]" not in line:
                continue
            channels.append(Channel(group, line, country_code))
    return channels


def main():  # pylint: disable=too-many-locals
    """Build the combined playlist.m3u8 and one per-country playlist."""
    base_dir = Path(__file__).resolve().parent

    lists_dir = base_dir / "lists"
    dir_playlists = base_dir / "playlists"

    dir_playlists.mkdir(exist_ok=True)

    with open(base_dir / "epglist.txt", encoding='utf-8') as epg_file:
        epg_urls = [line.strip() for line in epg_file if line.strip()]
    # The combined playlist carries every channel, so one combined feed covers it
    # without asking a player to fetch a hundred separate ones.
    combined_feeds = [url for url in epg_urls if epg_feed_code(url) == EPG_COMBINED_CODE]
    head_playlist = format_header(combined_feeds)

    with open(base_dir / "playlist.m3u8", "w", encoding='utf-8') as playlist:
        playlist.write(head_playlist)
        for filename in sorted(p.name for p in lists_dir.iterdir() if p.suffix == ".md"):
            if filename == "README.md":
                continue
            markup_path = lists_dir / filename
            country_path = dir_playlists / f"playlist_{filename[:-3]}.m3u8"
            country_key = filename[:-3]
            country_code = COUNTRY_CODES.get(country_key, "")
            channels = read_channels(markup_path, country_code)
            country_feeds = epg_feeds_for([channel.epg for channel in channels], epg_urls)
            print(f"Generating {country_key.replace('_', ' ').title()}")
            with open(country_path, "w", encoding='utf-8') as playlist_country:
                playlist_country.write(format_header(country_feeds))
                for channel in channels:
                    m3u_line = channel.to_m3u_line()
                    print(m3u_line, file=playlist)
                    print(m3u_line, file=playlist_country)

if __name__ == "__main__":
    main()
