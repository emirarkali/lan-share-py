"""Short, human-readable access links for trusted networks."""
import secrets
import threading
import time

WORDS = """
air apple apron aqua arch arrow ash atlas autumn awake
baby back bag ball bamboo bank barn base bay beach bean bear bell berry bird
blue boat book boot bowl box bread brick bridge brook brown brush bubble bus
cake calm camp candle candy canoe car card cat cave chair chess city clay
clock cloud coast cocoa cold coral corn cow creek crown cup
dance dawn day deer desk dew dog door dream drum duck dune dust
eagle earth east echo egg elm end evening eye
fall farm fast fern field fire fish flag flame floor flower fly forest fox
fresh frog frost fruit fun
garden gate glass glow gold grape grass green grey guide
happy hat hawk heart hill home honey horse house
ice island ivory jazz jet joy juice jump
key kite kiwi lake lamp land leaf lemon light lime lion little long lucky
map maple mark meadow milk mint moon mouse music
nature nest new night north nut ocean old olive open orange owl
page palm panda paper park peach pear pen pine pink plant plate pond pool
queen quiet rain red rice river road rock rose round ruby
sand sea seed shell ship shoe sky slow small snow soft song south space
spring star stone storm stream sugar sun sunny sweet
table tea tiger time town train tree turtle
valley van warm water wave west whale white wild wind winter wood
yellow young zebra
acorn amber angel ant art axe
baker band belt bench bike black bloom bone breeze bright button
camel cherry circle clear cliff club coffee coin comet cotton crystal
dark deep diamond dolphin ember engine fair feather fence 
fog fork free friend giant gift goat grain great guitar
half hand harbor head high hope hot ink jar jelly king ladder lane large
lock magic melon metal mist morning mountain navy noon
oak oil pearl piano plum pony purple rabbit radio reef ring
roof rope sail salt seal silver smile sound spark spoon square
summer tall tent tiny toast tower trail violet walk wheel wing wolf yard
""".split()


def new_token():
    return "-".join(secrets.choice(WORDS) for _ in range(3))


class AttemptLimit:
    """Bound incorrect URL guesses per client within a one-minute window."""

    def __init__(self):
        self.lock = threading.Lock()
        self.failures = {}
        self.reset_at = time.monotonic() + 60

    def allow(self, client, valid):
        with self.lock:
            now = time.monotonic()
            if now >= self.reset_at:
                self.failures.clear()
                self.reset_at = now + 60
            count = self.failures.get(client, 0)
            if count >= 30:
                return False
            if not valid:
                self.failures[client] = count + 1
            return True
