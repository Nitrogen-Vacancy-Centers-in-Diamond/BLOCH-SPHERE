import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export function createBlochSphere(container) {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 100);
  camera.up.set(0,0,1);
  camera.position.set(3.5,4.2,2.6);
  const renderer = new THREE.WebGLRenderer({antialias:true,alpha:true});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
  container.appendChild(renderer.domElement);
  const controls = new OrbitControls(camera,renderer.domElement);
  controls.enablePan = false;
  controls.minDistance=2.5; controls.maxDistance=12;
  controls.update(); controls.saveState();
  const sphere = new THREE.Mesh(new THREE.SphereGeometry(1,64,40),new THREE.MeshBasicMaterial({color:0x89a9d2,transparent:true,opacity:0.075,depthWrite:false,side:THREE.DoubleSide}));
  scene.add(sphere);
  function line(points,color,opacity=1){
    const geometry=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(...p)));
    const material=new THREE.LineBasicMaterial({color,transparent:opacity<1,opacity,depthWrite:false});
    scene.add(new THREE.Line(geometry,material));
  }
  function circle(fn,color,opacity){line(Array.from({length:129},(_,i)=>fn(i*2*Math.PI/128)),color,opacity);}
  for(let deg=30;deg<180;deg+=30){const a=deg*Math.PI/180;circle(t=>[Math.sin(a)*Math.cos(t),Math.sin(a)*Math.sin(t),Math.cos(a)],0x8493aa,deg===90?.8:.35);}
  for(let deg=0;deg<180;deg+=30){const a=deg*Math.PI/180;circle(t=>[Math.sin(t)*Math.cos(a),Math.sin(t)*Math.sin(a),Math.cos(t)],0x8493aa,.38);}
  function label(text,pos,color){
    const canvas=document.createElement('canvas');canvas.width=256;canvas.height=96;
    const ctx=canvas.getContext('2d');ctx.font='bold 48px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=color;ctx.fillText(text,128,48);
    const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
    const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:texture,depthTest:false}));sprite.position.set(...pos);sprite.scale.set(.52,.195,1);sprite.renderOrder=5;scene.add(sprite);
  }
  const axes=[[[1,0,0],0xef7777,'x |+⟩','|−⟩','#ef9999'],[[0,1,0],0x609bf2,'y |+i⟩','|−i⟩','#8ab7ff'],[[0,0,1],0xb4becd,'z |0⟩','|1⟩','#dbe3ef']];
  for(const [v,color,positive,negative,textColor] of axes){line([v.map(x=>-1.16*x),v.map(x=>1.16*x)],color);label(positive,v.map(x=>1.36*x),textColor);label(negative,v.map(x=>-1.33*x),textColor);}
  const arrow = new THREE.ArrowHelper(new THREE.Vector3(0,0,1),new THREE.Vector3(),1,0x4ade80,.13,.075);scene.add(arrow);
  const origin=new THREE.Mesh(new THREE.SphereGeometry(.023,16,12),new THREE.MeshBasicMaterial({color:0xcbd5e1}));scene.add(origin);
  const rotationAxis = new THREE.ArrowHelper(
    new THREE.Vector3(1, 0, 0), new THREE.Vector3(), 0.82, 0xe79bff, 0.12, 0.075
  );
  scene.add(rotationAxis);

  function updateRotationAxis({x, y, z}) {
    const direction = new THREE.Vector3(x, y, z);
    rotationAxis.visible = direction.lengthSq() > 0;
    if (rotationAxis.visible) rotationAxis.setDirection(direction.normalize());
  }

  const rotatingAxes = new THREE.Group();
  const rotatingX = new THREE.ArrowHelper(new THREE.Vector3(1, 0, 0),
    new THREE.Vector3(), 1.12, 0xffb36a, 0.11, 0.07);
  const rotatingY = new THREE.ArrowHelper(new THREE.Vector3(0, 1, 0),
    new THREE.Vector3(), 1.12, 0x72e8df, 0.11, 0.07);
  rotatingAxes.add(rotatingX, rotatingY);
  rotatingAxes.visible = false;
  scene.add(rotatingAxes);

  const trailGeometry = new THREE.BufferGeometry();
  const trail = new THREE.Line(trailGeometry, new THREE.LineBasicMaterial({color: 0xff983e}));
  trail.frustumCulled = false;
  scene.add(trail);

  function updateTrajectory(points) {
    let position = trailGeometry.getAttribute('position');
    if (points.length > (position?.count ?? 0)) {
      const capacity = 2 ** Math.ceil(Math.log2(points.length));
      trailGeometry.dispose();
      position = new THREE.BufferAttribute(new Float32Array(3 * capacity), 3);
      position.setUsage(THREE.DynamicDrawUsage);
      trailGeometry.setAttribute('position', position);
    }
    points.forEach(({x, y, z}, index) => position.setXYZ(index, x, y, z));
    if (position) position.needsUpdate = true;

    setTrajectoryLength(points.length);
  }

  function setTrajectoryLength(length) {
    trail.visible = length > 1;
    trailGeometry.setDrawRange(0, length);
  }

  function resize(){const w=container.clientWidth,h=container.clientHeight;if(!w||!h)return;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);}
  new ResizeObserver(resize).observe(container);resize();
  renderer.setAnimationLoop(()=>{controls.update();renderer.render(scene,camera);});
  return {
    camera, controls, updateTrajectory, setTrajectoryLength, updateRotationAxis,
    updateVector({x, y, z}) {
      const vector = new THREE.Vector3(x, y, z);
      arrow.visible = vector.lengthSq() > 0;
      if (arrow.visible) {
        arrow.setDirection(vector.clone().normalize());
        arrow.setLength(vector.length(), 0.13, 0.075);
      }
    },
    updateRotatingAxes(angle, visible) {
      rotatingAxes.visible = visible;
      rotatingAxes.rotation.z = angle;
    },
    resetView() { controls.reset(); },
  };
}

export function synchronizeCameras(views) {
  let syncing = false;
  for (const source of views) {
    source.controls.addEventListener('change', () => {
      if (syncing) return;
      syncing = true;
      for (const view of views) {
        if (view === source) continue;
        view.camera.position.copy(source.camera.position);
        view.controls.target.copy(source.controls.target);
        view.controls.update();
      }
      syncing = false;
    });
  }
}
