// Build the distributable renderer from the same pinned Three.js as the game.
export {
  BufferGeometry, DirectionalLight, HemisphereLight, LineBasicMaterial, LineLoop, LineSegments,
  Mesh, MeshBasicMaterial, OrthographicCamera, PlaneGeometry, Scene, SRGBColorSpace,
  TextureLoader, Vector3, WebGLRenderer
} from '../../vendor/three-0.187.0/build/three.module.js';
export { GLTFLoader } from '../../vendor/three-0.187.0/examples/jsm/loaders/GLTFLoader.js';
