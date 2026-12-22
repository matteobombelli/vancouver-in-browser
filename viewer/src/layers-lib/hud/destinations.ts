/** "Go to" list. Camera then target, each as map east, north, height (m). Every pose was checked by screenshot. */
type P = [number, number, number]
export const OVERVIEWS: [string, P, P][] = [
  ['Downtown from the harbour', [491250, 5460600, 480], [491250, 5459350, 40]],
  ['Over Coal Harbour', [490300, 5460150, 380], [491200, 5459350, 30]],
  ['Downtown from the east', [492350, 5458950, 420], [491200, 5459200, 40]],
  ['Straight down', [491250, 5459245, 1300], [491250, 5459250, 0]],
]
export const PLACES: [string, P, P][] = [
  ['Canada Place', [491740, 5459770, 95], [491900, 5459565, 25]],
  ['Convention Centre', [491330, 5459850, 140], [491540, 5459580, 20]],
  ['Jack Poole Plaza', [491340, 5459790, 75], [491470, 5459610, 15]],
  ['Harbour Green Park', [491040, 5459900, 80], [491170, 5459690, 8]],
  ['Coal Harbour marina', [490900, 5460180, 150], [490800, 5459860, 0]],
  ['Waterfront Station', [491960, 5459330, 100], [491874, 5459223, 20]],
  ['Marine Building', [491610, 5459345, 125], [491487, 5459424, 65]],
  ['Burrard & W Georgia', [491135, 5459140, 55], [491270, 5459008, 35]],
  ['Christ Church Cathedral', [491160, 5459150, 70], [491245, 5459088, 38]],
  ['Hotel Vancouver', [491400, 5458935, 170], [491196, 5459006, 80]],
  ['Vancouver Art Gallery', [491330, 5459000, 120], [491230, 5458890, 40]],
  ['Robson Square', [491230, 5458850, 120], [491100, 5458740, 35]],
  ['Robson Street', [491060, 5458965, 55], [490920, 5459105, 38]],
  ['Living Shangri-La', [491240, 5459060, 200], [491001, 5459225, 130]],
]
