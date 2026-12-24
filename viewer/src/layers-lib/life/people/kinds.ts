/** The people (and their dogs): WHAT in the state = index here; everything else about how someone looks comes from SEED (people/look.ts), so that the simulation need not know it. No three.js here. */
export interface Body { name: string; /** metres tall, on average */ tall: number; /** m/s when strolling along */ pace: number; share: number }
export const BODIES: Body[] = [
  { name: 'man', tall: 1.76, pace: 1.4, share: 44 }, { name: 'woman', tall: 1.64, pace: 1.36, share: 45 }, { name: 'older person', tall: 1.66, pace: 1.05, share: 8 }, { name: 'teenager', tall: 1.62, pace: 1.4, share: 5 }, { name: 'child', tall: 1.2, pace: 1.1, share: 3 },
  { name: 'dog', tall: .55, pace: 1.3, share: 0 },
]
/** What someone does: 5 bits in BITS (x POSE). The first two follow the speed by themselves. */
export const ACT = ['walk', 'run', 'stand', 'phone', 'talk', 'listen', 'sit', 'sit forward', 'sit on ground', 'lie', 'wave', 'eat', 'lean', 'play guitar', 'throw', 'kick', 'crouch', 'swing', 'stretch', 'work', 'push', 'lead dog', 'drink', 'read', 'dance', 'jump', 'point', 'hold rail', 'type', 'carry', 'smoke break', 'bend'] as const
export type Act = typeof ACT[number]
/** What someone has with them: MORE. */
export const GEAR = ['nothing', 'backpack', 'shoulder bag', 'shopping bags', 'phone in hand', 'coffee', 'stroller', 'umbrella', 'suitcase', 'dog on leash', 'yoga mat', 'skateboard', 'white cane', 'walker', 'wheelchair', 'instrument', 'helmet', 'headphones'] as const
export type Gear = typeof GEAR[number]
