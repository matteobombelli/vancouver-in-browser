/** Markup and styles of the interface. #ui has pointer-events none; only the controls turn it back on. */
const CSS = `
.hud{position:absolute;inset:0;text-shadow:0 1px 3px rgba(0,0,0,.6)}
.hud .pill{background:rgba(12,18,24,.66);border-radius:12px;box-shadow:0 2px 12px rgba(0,0,0,.18)}
.hud button{font:inherit;color:inherit;text-shadow:inherit;cursor:pointer;border:0;pointer-events:auto;background:none}
.hud button.pill{background:rgba(12,18,24,.66);min-height:40px;padding:8px 16px}
.hud button.pill:hover,.hud li button:hover{background:rgba(48,62,76,.85)}
.hud :focus-visible{outline:2px solid #fff;outline-offset:2px;box-shadow:0 0 0 5px rgba(0,0,0,.6)}
.hud [hidden]{display:none!important}
.hud .where{position:absolute;left:max(16px,env(safe-area-inset-left));bottom:max(16px,env(safe-area-inset-bottom));max-width:min(420px,calc(100% - 144px));padding:10px 16px}
.hud .street{font-size:17px;font-weight:600}
.hud .height{font-size:12px;opacity:.75;font-variant-numeric:tabular-nums}
.hud .credits-link{position:absolute;right:max(16px,env(safe-area-inset-right));bottom:max(16px,env(safe-area-inset-bottom));text-decoration:underline;text-underline-offset:3px;z-index:2}
.hud .go{position:absolute;right:max(16px,env(safe-area-inset-right));top:max(16px,env(safe-area-inset-top))}
.hud .foot{position:absolute;right:calc(max(16px,env(safe-area-inset-right)) + 80px);top:max(16px,env(safe-area-inset-top))}
.hud .foot[aria-pressed=true]{background:#e9eef2;color:#111a22;text-shadow:none}
.hud .time{position:absolute;right:calc(max(16px,env(safe-area-inset-right)) + 156px);top:max(16px,env(safe-area-inset-top));width:min(320px,calc(100% - 188px));height:40px;box-sizing:border-box;display:flex;align-items:center;gap:8px;padding:0 12px 0 4px;pointer-events:auto}
.hud .play{flex:none;width:32px;height:32px;padding:0;border-radius:8px;display:grid;place-items:center}
.hud .play:hover{background:rgba(48,62,76,.85)}
.hud .play svg{width:14px;height:14px;fill:currentColor}
.hud .play .pause,.hud .play.on .run{display:none}
.hud .play.on .pause{display:block}
.hud .clock{flex:none;width:4.7em;font-variant-numeric:tabular-nums;white-space:nowrap}
.hud .time input{flex:1;min-width:0;height:32px;margin:0;appearance:none;background:none;cursor:pointer;border-radius:6px}
.hud .time input::-webkit-slider-runnable-track{height:8px;border-radius:4px;box-shadow:0 0 0 1px rgba(255,255,255,.55);background:linear-gradient(90deg,#0b1430 25%,#e08a58 29.5%,#8ec5f0 36%,#8ec5f0 72%,#e0764a 79.5%,#0b1430 85%)}
.hud .time input::-webkit-slider-thumb{appearance:none;width:16px;height:16px;margin-top:-4px;border-radius:50%;background:#fff;border:2px solid #111a22;box-shadow:0 0 0 1px #fff}
.hud .time input::-moz-range-track{height:8px;border-radius:4px;box-shadow:0 0 0 1px rgba(255,255,255,.55);background:linear-gradient(90deg,#0b1430 25%,#e08a58 29.5%,#8ec5f0 36%,#8ec5f0 72%,#e0764a 79.5%,#0b1430 85%)}
.hud .time input::-moz-range-thumb{width:12px;height:12px;border-radius:50%;background:#fff;border:2px solid #111a22}
.hud .list{position:absolute;right:max(16px,env(safe-area-inset-right));top:calc(max(16px,env(safe-area-inset-top)) + 48px);width:260px;max-height:calc(100% - 200px);overflow:auto;overscroll-behavior:contain;pointer-events:auto;padding:8px}
.hud h2{font-size:12px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;opacity:.7;margin:8px 10px 4px}
.hud ul{list-style:none;margin:0;padding:0}
.hud li button{display:block;width:100%;text-align:left;padding:8px 10px;border-radius:8px}
.hud .list :focus-visible{outline-offset:-2px;box-shadow:none}
.hud .help{position:absolute;left:50%;top:calc(max(16px,env(safe-area-inset-top)) + 56px);transform:translateX(-50%);width:max-content;max-width:calc(100% - 32px);box-sizing:border-box;padding:12px 20px;text-align:center;transition:opacity .6s,visibility .6s}
.hud .help span{display:inline-block;margin:2px 10px}
.hud .help.off{opacity:0;visibility:hidden}
.hud .help button{margin:6px 0 0;padding:6px 12px;border-radius:8px;background:rgba(48,62,76,.85)}
.hud .help button:hover{background:rgba(72,90,108,.95)}
.hud .help button b{font-weight:600}
.hud .credits{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(480px,calc(100% - 32px));max-height:calc(100% - 144px);overflow:auto;box-sizing:border-box;padding:20px 24px;pointer-events:auto;background:rgba(12,18,24,.93);z-index:1}
.hud .credits h2{margin:0 0 12px;font-size:14px}
.hud .credits p{margin:0 0 12px}
.hud .credits a{color:#bfe0ff}
.hud.bare>:not(.credits-link,.credits){display:none}
@media(prefers-reduced-motion:reduce){.hud .help{transition:none}}
`
const link = (href: string, text: string) => `<a href="${href}" target="_blank" rel="noopener">${text}</a>`
const OGL = 'https://open-data-portal-metrovancouver.hub.arcgis.com/pages/Open%20Government%20Licence'
const CREDITS = `
<p>Route and arrival data used in this product or service is provided by permission of TransLink. TransLink assumes no responsibility for the accuracy or currency of the Data used in this product or service. ${link('https://www.translink.ca/about-us/doing-business-with-translink/app-developer-resources/terms-of-use', 'Terms')}, timetable of 24 December 2026.</p>
<p>Contains information licensed under the Open Government Licences of <a href="https://opendata.vancouver.ca/pages/licence/" target="_blank" rel="noopener">Vancouver</a> (City open data), ${link(OGL, 'Metro Vancouver')} (LiDAR 2022, land cover 2020), ${link('https://geoweb.dnv.org/', 'North Vancouver')} (District GEOweb), ${link('https://data.burnaby.ca/pages/open-government-licence', 'Burnaby')} (City open data), ${link('https://www2.gov.bc.ca/gov/content?id=A519A56BC2BF44E4A008B33FCF527F61', 'British Columbia')} (ParcelMap BC; not a source for legal boundaries) and ${link('https://open.canada.ca/en/open-government-licence-canada', 'Canada')} (Natural Resources Canada, MRDEM-30).</p>
<p>University of British Columbia: ${link('https://github.com/UBCGeodata/ubc-geospatial-opendata', 'UBC Geospatial Open Data')}, ${link('http://www.opendatacommons.org/licenses/pddl/1.0/', 'PDDL 1.0')}.</p>
<p>Overture Maps Foundation, ${link('https://www.openstreetmap.org/copyright', '© OpenStreetMap contributors')}, Microsoft: ${link('https://opendatacommons.org/licenses/odbl/1-0/', 'ODbL 1.0')}. Our merged building and road tables are offered under the same licence.</p>
<p>Shop fronts, doors and colours along the main streets were read from street photos by contributors to ${link('https://www.mapillary.com/', 'Mapillary')}, ${link('https://creativecommons.org/licenses/by-sa/4.0/', 'CC BY-SA 4.0')}. No photo is shown.</p>
<p>Shop names outside Vancouver: Overture Maps Places with data from Meta, Microsoft, DAC, Uberall, PinMeTo, RenderSEO, Birdeye, BrightQuery and OpenTravel Alliance (${link('https://cdla.dev/permissive-2-0/', 'CDLA Permissive 2.0')}), AllThePlaces (CC0) and Foursquare (${link('https://opensource.foursquare.com/places-notice-txt/', 'notice')}, ${link('https://www.apache.org/licenses/LICENSE-2.0', 'Apache 2.0')}; Copyright 2024 Foursquare Labs, Inc. All rights reserved; changed by Overture and by us).</p>
<p>Far mountains: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.</p>
<p>Surfaces, leaves, plants and furniture: ${link('https://polyhaven.com/license', 'Poly Haven')} and ${link('https://docs.ambientcg.com/license/', 'ambientCG')} (CC0), with thanks.</p>
<p>Software: ${link('https://github.com/mrdoob/three.js', 'three.js')} (MIT), ${link('https://github.com/zeux/meshoptimizer', 'meshoptimizer')} (MIT). Built with ${link('https://github.com/3DBAG/roofer', 'roofer')} (GPL-3.0, used as a tool, not shipped).</p>
<p>What no record shows is invented: windows, wall materials, rooms, gardens, many doors, some cars, and everyone and everything that moves. Lanes, signals, tracks and bus, SeaBus and train lines are real; nobody shown is a real person.</p>`

export function build(ui: HTMLElement, touch: boolean) {
  const style = document.createElement('style')
  style.textContent = CSS
  document.head.append(style)
  const root = document.createElement('div')
  root.className = 'hud'
  const hints = touch
    ? ['Drag to look', 'Two fingers to move', 'Pinch to zoom']
    : ['Drag to look', 'WASD to move', 'F walk or fly', 'E / Q up and down', 'Shift faster', 'Scroll to zoom', 'G go to', 'T play time', ', . step time', 'R weather', 'M sound', 'B motion blur', 'H hide', '? help']
  root.innerHTML = `
<button type="button" class="pill go" aria-expanded="false" aria-controls="hud-list">Go to</button>
<button type="button" class="pill foot" aria-pressed="false">Walk</button>
<div class="pill time" role="group" aria-label="Time of day">
<button type="button" class="play" aria-label="Play the day"><svg class="run" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 1l11 6-11 6z"/></svg><svg class="pause" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 1h4v12H2zM8 1h4v12H8z"/></svg></button>
<span class="clock"></span>
<input type="range" min="0" max="1435" step="5" aria-label="Time of day">
</div>
<nav class="pill list" id="hud-list" aria-label="Go to" hidden></nav>
<div class="pill help">${hints.map(h => `<span>${h}</span>`).join('')}<br><button type="button" class="blur" role="switch" aria-checked="true">Motion blur: <b>on</b></button></div>
<div class="pill where"><div class="street">Vancouver</div><div class="area" hidden></div><div class="height"></div></div>
<div class="pill credits" role="dialog" aria-label="Credits" hidden><h2>Credits</h2>${CREDITS}<button type="button" class="pill close">Close</button></div>
<button type="button" class="credits-link" aria-expanded="false">Credits</button>`
  ui.append(root)
  const q = <T extends Element = HTMLElement>(s: string) => root.querySelector(s) as unknown as T
  return { root, go: q<HTMLButtonElement>('.go'), foot: q<HTMLButtonElement>('.foot'), list: q('.list'), help: q('.help'), blur: q<HTMLButtonElement>('.blur'), where: q('.where'), street: q('.street'), area: q('.area'),
    height: q('.height'), credits: q('.credits'), close: q<HTMLButtonElement>('.close'), link: q<HTMLButtonElement>('.credits-link') }
}
