"""Mapillary's camera: world <-> picture. rot = angle-axis, world (east, north, up) to camera (right, down, forward); par = focal length (share of the longer side), k1, k2."""
import numpy as np
def turn(r):
    r = np.asarray(r, float); a = np.linalg.norm(r); k = r/max(a, 1e-12); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K
def see(c, P, size):
    """c: a photo's row (cam, rot, par), P: n x 3 metres from the camera (east, north, up); size: the picture's (w, h) in pixels -> u, v, in front of the lens."""
    X = P@turn(c.rot).T; w, h = size; x, y, z = X.T
    if getattr(c, 'over', False): x, y = -x, -y
    if c.cam == 'spherical':
        return (np.arctan2(x, z)/(2*np.pi)+.5)*w, (np.arctan2(y, np.hypot(x, z))/np.pi+.5)*h, np.ones(len(P), bool)
    f, k1, k2 = c.par[:3]; r = np.hypot(x, y); ok = z > .05*np.abs(r)+.05; zz = np.where(ok, z, 1.)
    if c.cam == 'fisheye': t = np.arctan2(r, zz); s = np.where(r > 1e-9, t*(1+k1*t**2+k2*t**4)/np.maximum(r, 1e-9), 1/zz); ok &= t < 1.4
    else: q = (r/zz)**2; s = (1+k1*q+k2*q*q)/zz; ok &= 1+3*k1*q+5*k2*q*q > .05       # past the turning point the lens formula folds back
    m = max(w, h); u, v = f*s*x*m+w/2, f*s*y*m+h/2; return u, v, ok & (u >= 0) & (v >= 0) & (u < w-1) & (v < h-1)
