/** The people of the city and their dogs.
 *
 *  WHAT THIS EXPECTS OF THE SIMULATION (sim/walkers.ts keeps to the same; units are metres, radians, seconds):
 *  - X, Z = the point between the feet, Y = the ground under them, YAW = the way the chest faces. Everyone stays upright: PITCH only says how the ground climbs
 *    along YAW (up = positive), so that feet follow a hill, a ramp or stairs. SPEED and WAY must agree: WAY grows by the ground covered, and by nothing else.
 *  - The act goes into BITS (x POSE) as an index into ACT. 'walk' and 'run' follow SPEED by themselves (it is a run from about 2.1 m/s); any other act of the arms goes on while walking
 *    ('phone', 'talk', 'listen', 'wave', 'eat', 'drink', 'carry', 'push', 'point', 'lead dog', ...), and is done standing when SPEED = 0. Just write a new act: the change takes half a second here.
 *  - SEATED: with SPEED = 0 and PITCH between .25 and 1.2, PITCH is the height of a seat above the floor, and the act is done sitting on it: 'talk' on a bench, 'eat' at a table, 'play guitar' on a wall.
 *    Then Y = the seat's SURFACE (not the floor), X, Z = the middle of where they sit, YAW = the way the knees point. 'sit', 'sit forward', 'type' and 'swing' are always seated: PITCH = 0 there means .45.
 *    Sitting down: write act, Y and PITCH in one step and let X, Z glide to the seat within about half a second; the floor under them is Y - PITCH, so nobody jumps.
 *  - 'sit on ground', 'lie', 'crouch', 'stretch': Y = the ground. X, Z = where the hips are. Lying on the back, feet towards YAW, head 0.85 m the other way.
 *  - 'lean': back against a wall that is .32 behind X, Z. 'hold rail': a rail about 1 m high, .4 in front of X, Z.
 *  - MORE = index into GEAR (0 = nothing). Stroller, walker and wheelchair need 1.3, .8 and .8 m of room in front of X, Z; a suitcase 1 m behind. Whoever has a wheelchair sits by themselves: Y = the ground, SPEED rolls it.
 *  - Dogs (WHAT = 5): X, Y, Z = the ground under the middle of the dog; MORE = the owner's slot, or -1 for none; the leash (at most 2 m) runs from the owner's LEFT hand, so the dog goes at the left or in front;
 *    the owner's MORE is 'dog on leash'. Acts: by SPEED walk, trot (from 1.8 m/s); 'stand', 'sit', 'lie', 'crouch' = sniffs the ground.
 *  - WEATHER (core/weather.ts) is read here: 'umbrella' in MORE is carried furled and goes up by itself when it rains, unless they sit; jackets, hoods and toques come with rain, cold and snow, put on out of sight.
 *    Whoever takes out an umbrella: write MORE again with the same SEED, without FRESH.
 *  - BORN: fades in over a second from then. SEED decides everything else about the looks. */
import { type PerspectiveCamera } from 'three'
import type { LayerFactory } from '../core/types'
import { life } from '../layers-lib/life/host'
import { crowd } from '../layers-lib/life/people/crowd'
import { trial } from '../layers-lib/life/people/line'
export { seatGuest, type Guest } from '../layers-lib/life/people/crowd'
const make: LayerFactory = ctx => {
  const mode = new URLSearchParams(location.search).get('people'), h = life(), them = crowd(ctx); let test: ReturnType<typeof trial> | undefined
  return { name: 'people', busy: () => h.busy() || them.busy(), update(dt, camera) {
    h.update(dt, camera); if (mode && !test && !them.busy()) test = trial(mode, ctx.groundAt, (camera as PerspectiveCamera).position.clone())
    test?.update(); them.update(test?.fleet ?? h.people, camera)
  } }
}
export default make
