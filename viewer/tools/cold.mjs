// --cold: like a first visit. macOS keeps compiled shaders between runs, so give every fragment shader a line of its own.
export const COLD = `(() => { const R = 1e4 + Math.floor(Math.random() * 1e6), P = WebGL2RenderingContext.prototype, f = P.shaderSource
  P.shaderSource = function (s, t) { return f.call(this, s, this.getShaderParameter(s, this.SHADER_TYPE) === this.FRAGMENT_SHADER ? t.replace(/void\\s+main\\s*\\(\\s*(void)?\\s*\\)\\s*\\{/, m => m + ' if (gl_FragCoord.x < -' + R + '.) discard; ') : t) } })()`
