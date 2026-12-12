const m = (cm) => (cm || 0) / 100;

export function getObjectBounds3D(obj) {
  const depth = m(obj.depth || 80);
  switch (obj.subType) {
    case 'ac':
      if ((obj.depth || 0) >= 120) return { y: depth / 2, height: depth };
      return { y: 2.2, height: 0.32 };
    case 'light':
      return { y: 2.45, height: 0.55 };
    case 'curtain':
      return { y: 1.3, height: 2.5 };
    case 'tv':
      return { y: 1.18, height: 0.8 };
    case 'sensor':
      return { y: 1.45, height: 0.12 };
    case 'socket':
      return { y: 0.3, height: 0.14 };
    default:
      return { y: depth / 2, height: depth };
  }
}
