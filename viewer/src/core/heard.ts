/** Who can be heard, and where: whatever moves and makes a sound reports here; layers/sound.ts asks a few times a second and plays the nearest. Vehicles and people need not report: the sound layer reads their slots itself (layers-lib/life/host.ts). */
export interface Voice {
  /** the same as long as it is the same thing */ id: number
  /** what it is: 'skytrain i' (the oldest cars, Mark I), 'skytrain' (later ones on the Expo and Millennium lines), 'canada line', 'west coast express', 'freight', 'seabus', 'ferry', 'boat', 'yacht', 'tug', 'freighter', 'seaplane', 'airliner', 'helicopter', 'crow', 'gull', 'goose', 'duck', 'songbird', 'pigeon', 'heron', 'eagle', 'hawk', 'dog', 'seal', ... */ kind: string
  x: number; y: number; z: number; /** m/s */ speed: number; /** 0..1: how hard it works (starting, climbing), or how excited it is */ effort?: number; /** goes up by one with each single call: a horn, a chime of closing doors, a caw */ call?: number; /** which one, if there are several: 'horn', 'doors', 'engine'; birds: 'drake', 'hen', 'snow', 'starling', 'sparrow', 'swallow', 'wings' (a flock taking off), 'flock' (far crows: effort = how many) */ which?: string
}
const all = new Map<string, () => readonly Voice[]>()
/** heard('rides', () => voices): give the same array again and again rather than a new one; only what is within about 1.5 km of the camera (big horns: 6 km). */
export const heard = (layer: string, voices: () => readonly Voice[]) => { all.set(layer, voices); return () => all.delete(layer) }
export const voices = () => all
