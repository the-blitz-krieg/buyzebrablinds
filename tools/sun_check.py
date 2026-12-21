# Validate the NOAA sun algorithm (ported to JS for the homepage) against astral.
import math, datetime as dt
from zoneinfo import ZoneInfo
from astral import Observer
from astral.sun import sun, elevation
IST=ZoneInfo("Asia/Kolkata")
def noaa(lat, lon, y, m, d, tz=5.5):
    # Julian day at local noon
    a=(14-m)//12; yy=y+4800-a; mm=m+12*a-3
    jdn=d+(153*mm+2)//5+365*yy+yy//4-yy//100+yy//400-32045
    jd=jdn+(12-tz)/24.0 - 0.5 + 0.5  # noon local approx in UT
    jd=jdn - 0.5 + (12-tz)/24.0
    T=(jd-2451545)/36525
    L0=(280.46646+T*(36000.76983+T*0.0003032))%360
    M=357.52911+T*(35999.05029-0.0001537*T)
    e=0.016708634-T*(0.000042037+0.0000001267*T)
    Mr=math.radians(M)
    C=math.sin(Mr)*(1.914602-T*(0.004817+0.000014*T))+math.sin(2*Mr)*(0.019993-0.000101*T)+math.sin(3*Mr)*0.000289
    tl=L0+C
    om=125.04-1934.136*T
    lam=tl-0.00569-0.00478*math.sin(math.radians(om))
    eps0=23+(26+(21.448-T*(46.815+T*(0.00059-T*0.001813)))/60)/60
    eps=eps0+0.00256*math.cos(math.radians(om))
    dec=math.degrees(math.asin(math.sin(math.radians(eps))*math.sin(math.radians(lam))))
    yv=math.tan(math.radians(eps/2))**2
    L0r=math.radians(L0)
    eqt=4*math.degrees(yv*math.sin(2*L0r)-2*e*math.sin(Mr)+4*e*yv*math.sin(Mr)*math.cos(2*L0r)-0.5*yv*yv*math.sin(4*L0r)-1.25*e*e*math.sin(2*Mr))
    noon=720-4*lon-eqt+tz*60
    def ha(h):
        x=(math.sin(math.radians(h))-math.sin(math.radians(lat))*math.sin(math.radians(dec)))/(math.cos(math.radians(lat))*math.cos(math.radians(dec)))
        if x<-1 or x>1: return None
        return math.degrees(math.acos(x))
    hs=ha(-0.833); h30=ha(30)
    noon_alt=90-abs(lat-dec)
    return dict(rise=noon-4*hs, set=noon+4*hs, low=noon+4*h30 if h30 else None, noon=noon, noon_alt=noon_alt, dec=dec)
fmt=lambda mins: "%d:%02d"%(int(mins//60), int(round(mins%60))) if mins is not None else None
cases=[("Kochi",9.9399,76.2602),("Chennai",13.0878,80.2785),("Bengaluru",12.9719,77.5937),("Bidar",17.9104,77.5199)]
for name,la,lo in cases:
    o=Observer(la,lo)
    for d in [dt.date(2027,4,15),dt.date(2026,12,19),dt.date(2027,6,21)]:
        r=noaa(la,lo,d.year,d.month,d.day)
        s=sun(o,date=d,tzinfo=IST)
        # astral time when elevation drops below 30 in afternoon
        t=dt.datetime(d.year,d.month,d.day,12,0,tzinfo=IST); low=None
        while t.hour<19:
            if elevation(o,t)<30: low=t; break
            t+=dt.timedelta(minutes=1)
        print(name,d,"rise",fmt(r['rise']),s['sunrise'].strftime('%H:%M'),"set",fmt(r['set']),s['sunset'].strftime('%H:%M'),"low",fmt(r['low']),low.strftime('%H:%M') if low else None,"noonalt %.0f"%r['noon_alt'])
