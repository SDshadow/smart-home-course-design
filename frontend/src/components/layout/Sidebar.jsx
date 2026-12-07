import React, { useState } from 'react';
import { useUIStore } from '../../store/useUIStore';
import { Search, Square, DoorOpen, BedDouble, ChefHat, Bath, Palette, Cpu, Lightbulb } from 'lucide-react';
import { useCatalogStore } from '../../store/useCatalogStore';

const thumbs = Object.keys({
  sofa: 1, bed: 1, table: 1, chair: 1, wardrobe: 1, tvunit: 1, desk: 1, bookshelf: 1,
  counter: 1, fridge: 1, stove: 1, sink: 1, bathtub: 1, toilet: 1, basin: 1, shower: 1,
  door: 1, window: 1, ac: 1, curtain: 1, dehumidifier: 1, tv: 1, socket: 1, sensor: 1,
  light: 1, floor: 1, planter: 1,
});

const thumbFor = (item) => {
  const key = item.subType || item.key;
  return thumbs.includes(key) ? `/thumbs/${key}.svg` : null;
};

const categories = [
  { id: 'walls', icon: Square, label: '墙体' },
  { id: 'doors', icon: DoorOpen, label: '门窗' },
  { id: 'furniture', icon: BedDouble, label: '家具' },
  { id: 'devices', icon: Cpu, label: '智能设备' },
  { id: 'lighting', icon: Lightbulb, label: '照明' },
  { id: 'kitchen', icon: ChefHat, label: '厨房' },
  { id: 'bathroom', icon: Bath, label: '卫浴' },
  { id: 'materials', icon: Palette, label: '地面与软装' },
];

const catalogItems = {
  furniture: [
    { name: '沙发', price: 45000, type: 'furniture', subType: 'sofa', width: 200, height: 80, depth: 85, color: '#6366F1', icon: 'SOFA' },
    { name: '双人床', price: 35000, type: 'furniture', subType: 'bed', width: 160, height: 200, depth: 50, color: '#8B5CF6', icon: 'BED' },
    { name: '餐桌', price: 25000, type: 'furniture', subType: 'table', width: 160, height: 90, depth: 75, color: '#A16207', icon: 'TBL' },
    { name: '衣柜', price: 28000, type: 'furniture', subType: 'wardrobe', width: 180, height: 60, depth: 200, color: '#7C3AED', icon: 'WRD' },
    { name: '电视柜', price: 18000, type: 'furniture', subType: 'tvunit', width: 180, height: 40, depth: 55, color: '#374151', icon: 'TV' },
    { name: '书桌', price: 15000, type: 'furniture', subType: 'desk', width: 120, height: 60, depth: 75, color: '#92400E', icon: 'DSK' },
    { name: '椅子', price: 8000, type: 'furniture', subType: 'chair', width: 50, height: 50, depth: 90, color: '#0D9488', icon: 'CHR' },
    { name: '书架', price: 12000, type: 'furniture', subType: 'bookshelf', width: 120, height: 35, depth: 180, color: '#78350F', icon: 'BKS' },
  ],
  doors: [
    { name: '单开门', price: 15000, type: 'door', subType: 'door', width: 90, height: 15, depth: 210, color: '#92400E', icon: 'DR' },
    { name: '双开门', price: 22000, type: 'door', subType: 'door', width: 160, height: 15, depth: 210, color: '#78350F', icon: 'DDR' },
    { name: '窗户', price: 12000, type: 'window', subType: 'window', width: 120, height: 10, depth: 120, color: '#0EA5E9', icon: 'WIN' },
    { name: '落地窗', price: 18000, type: 'window', subType: 'window', width: 180, height: 10, depth: 150, color: '#0284C7', icon: 'SLD' },
  ],
  kitchen: [
    { name: '橱柜台面', price: 35000, type: 'furniture', subType: 'counter', width: 240, height: 60, depth: 90, color: '#57534E', icon: 'CTR' },
    { name: '冰箱', price: 45000, type: 'furniture', subType: 'fridge', width: 70, height: 70, depth: 180, color: '#E5E7EB', icon: 'FRG' },
    { name: '灶台', price: 20000, type: 'furniture', subType: 'stove', width: 60, height: 60, depth: 90, color: '#1F2937', icon: 'STV' },
    { name: '水槽', price: 10000, type: 'furniture', subType: 'sink', width: 60, height: 50, depth: 85, color: '#9CA3AF', icon: 'SNK' },
  ],
  bathroom: [
    { name: '浴缸', price: 25000, type: 'furniture', subType: 'bathtub', width: 170, height: 75, depth: 60, color: '#E0F2FE', icon: 'BTH' },
    { name: '马桶', price: 8000, type: 'furniture', subType: 'toilet', width: 40, height: 65, depth: 40, color: '#F3F4F6', icon: 'WC' },
    { name: '洗手台', price: 12000, type: 'furniture', subType: 'basin', width: 55, height: 45, depth: 85, color: '#DBEAFE', icon: 'BSN' },
    { name: '淋浴房', price: 15000, type: 'furniture', subType: 'shower', width: 90, height: 90, depth: 210, color: '#BAE6FD', icon: 'SHR' },
  ],
  materials: [
    { name: '大理石地面', price: 8000, type: 'furniture', subType: 'floor', width: 200, height: 200, depth: 5, color: '#E2E8F0', icon: 'MRB' },
    { name: '木地板', price: 6000, type: 'furniture', subType: 'floor', width: 200, height: 200, depth: 5, color: '#92400E', icon: 'WD' },
    { name: '瓷砖', price: 3500, type: 'furniture', subType: 'floor', width: 200, height: 200, depth: 5, color: '#CBD5E1', icon: 'TIL' },
    { name: '地毯', price: 4500, type: 'furniture', subType: 'floor', width: 200, height: 200, depth: 3, color: '#7C3AED', icon: 'RUG' },
    { name: '石材台面', price: 12000, type: 'furniture', subType: 'counter', width: 180, height: 60, depth: 5, color: '#1E293B', icon: 'GRT' },
    { name: '绿植', price: 5000, type: 'furniture', subType: 'planter', width: 60, height: 60, depth: 80, color: '#166534', icon: 'PLNT' },
  ],
};

export default function Sidebar() {
  const {
    activeTab,
    setActiveTab,
    beginPaletteDrag,
    viewMode,
    setViewMode,
    isDrawingWall,
    toggleWallDrawing,
    setIsMeasuring,
    activeRoomId,
    setActiveRoomId,
  } = useUIStore();
  const { types, rooms, load: loadCatalog } = useCatalogStore();
  const [searchQuery, setSearchQuery] = useState('');
  const [brokenThumbs, setBrokenThumbs] = useState(() => new Set());

  React.useEffect(() => {
    loadCatalog();
  }, [loadCatalog]);

  const dynamicCatalog = React.useMemo(() => {
    const grouped = {};
    for (const item of types) {
      const category = item.category || 'furniture';
      if (!grouped[category]) grouped[category] = [];
      grouped[category].push({
        key: item.key,
        name: item.name,
        price: item.price || 0,
        type: category === 'doors' ? item.subType || item.key : 'furniture',
        subType: item.subType || item.key,
        width: item.width,
        height: item.height,
        depth: item.depth,
        color: item.color,
        icon: item.icon,
        capabilities: item.capabilities,
        isDevice: Boolean(item.capabilities && Object.keys(item.capabilities).length),
      });
    }
    return grouped;
  }, [types]);

  const handleMouseDown = (event, item) => {
    event.preventDefault();
    if (viewMode !== '2D') setViewMode('2D');
    beginPaletteDrag({ ...item, offsetX: event.clientX, offsetY: event.clientY });
  };

  const allItems = dynamicCatalog[activeTab] || catalogItems[activeTab] || [];
  const currentItems = searchQuery
    ? allItems.filter((item) => item.name.toLowerCase().includes(searchQuery.toLowerCase()))
    : allItems;

  return (
    <div className="sidebar">
      <div
        style={{
          padding: '16px 16px 12px',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div
          style={{
            fontSize: '0.7rem',
            fontWeight: 700,
            textTransform: 'uppercase',
            letterSpacing: '0.1em',
            color: 'var(--text-muted)',
            marginBottom: '10px',
          }}
        >
          组件库
        </div>

        <div style={{ position: 'relative' }}>
          <Search
            style={{
              position: 'absolute',
              left: '10px',
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--text-muted)',
            }}
            size={14}
          />
          <input
            type="text"
            placeholder="搜索家具或设备…"
            value={searchQuery}
            onChange={(event) => setSearchQuery(event.target.value)}
            style={{
              width: '100%',
              background: 'var(--bg-color)',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              padding: '9px 10px 9px 32px',
              fontSize: '0.78rem',
              color: 'var(--text-primary)',
              outline: 'none',
              fontFamily: 'inherit',
              transition: 'all 0.2s ease',
              fontWeight: 500,
            }}
            onFocus={(event) => {
              event.target.style.borderColor = 'var(--primary)';
              event.target.style.boxShadow = '0 0 0 3px rgba(124,58,237,0.1)';
            }}
            onBlur={(event) => {
              event.target.style.borderColor = 'var(--border-color)';
              event.target.style.boxShadow = 'none';
            }}
          />
        </div>

        <div style={{ marginTop: '10px' }}>
          <div
            style={{
              fontSize: '0.62rem',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.08em',
              color: 'var(--text-muted)',
              marginBottom: '5px',
            }}
          >
            当前房间
          </div>
          <select
            value={activeRoomId || ''}
            onChange={(event) => setActiveRoomId(event.target.value ? Number(event.target.value) : null)}
            style={{
              width: '100%',
              background: 'var(--bg-color)',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              padding: '8px 10px',
              fontSize: '0.76rem',
              color: 'var(--text-primary)',
              outline: 'none',
              fontFamily: 'inherit',
            }}
          >
            <option value="">未分配房间</option>
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        <div
          style={{
            width: '52px',
            borderRight: '1px solid var(--border-subtle)',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            padding: '8px 0',
            gap: '2px',
            background: 'var(--bg-color)',
          }}
        >
          {categories.map((category) => {
            const Icon = category.icon;
            const isActive = activeTab === category.id;

            return (
              <button
                key={category.id}
                data-testid={`sidebar-category-${category.id}`}
                onClick={() => {
                  setActiveTab(category.id);
                  setSearchQuery('');
                }}
                className="tooltip-container"
                data-tooltip={category.label}
                style={{
                  cursor: 'pointer',
                  border: 'none',
                  padding: '10px',
                  borderRadius: 'var(--radius-sm)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: isActive ? 'rgba(124, 58, 237, 0.12)' : 'transparent',
                  color: isActive ? 'var(--primary-light)' : 'var(--text-muted)',
                  transition: 'all 0.2s ease',
                  position: 'relative',
                }}
              >
                {isActive && (
                  <div
                    style={{
                      position: 'absolute',
                      left: '0',
                      top: '50%',
                      transform: 'translateY(-50%)',
                      width: '3px',
                      height: '16px',
                      borderRadius: '0 3px 3px 0',
                      background: 'var(--primary-gradient)',
                    }}
                  />
                )}
                <Icon size={17} strokeWidth={isActive ? 2.2 : 1.8} />
              </button>
            );
          })}
        </div>

        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '10px',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          {activeTab === 'walls' && (
            <div
              className="drag-item select-none"
              data-testid="wall-tool-toggle"
              onClick={() => {
                if (viewMode !== '2D') setViewMode('2D');
                toggleWallDrawing();
                setIsMeasuring(false);
              }}
              style={{
                cursor: 'pointer',
                borderColor: isDrawingWall ? 'rgba(124, 58, 237, 0.3)' : undefined,
                background: isDrawingWall ? 'rgba(124,58,237,0.08)' : undefined,
                boxShadow: isDrawingWall
                  ? '0 0 0 1px rgba(124,58,237,0.2), 0 4px 12px rgba(124,58,237,0.1)'
                  : undefined,
              }}
            >
              <div
                style={{
                  width: '100%',
                  height: '56px',
                  background: isDrawingWall ? 'rgba(124,58,237,0.06)' : 'var(--bg-color)',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  transition: 'all 0.2s ease',
                }}
              >
                <Square
                  size={24}
                  style={{
                    color: isDrawingWall ? 'var(--primary-light)' : 'var(--text-muted)',
                    transition: 'color 0.2s',
                  }}
                />
              </div>
              <span
                style={{
                  fontSize: '0.78rem',
                  fontWeight: 600,
                  color: isDrawingWall ? 'var(--primary-light)' : 'var(--text-primary)',
                  transition: 'color 0.2s',
                }}
              >
                {isDrawingWall ? '正在绘制墙体' : '绘制墙体'}
              </span>
              <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)', textAlign: 'center', lineHeight: 1.4 }}>
                {isDrawingWall ? '在画布上点击起点和终点，再次点击此处退出。' : '点击进入墙体绘制模式'}
              </span>
            </div>
          )}

          {currentItems.map((item, index) => {
            const showThumb = Boolean(thumbFor(item)) && !brokenThumbs.has(item.subType || item.key);
            return (
            <div
              key={item.name}
              className="drag-item select-none animate-fade-in"
              data-testid={`catalog-item-${item.name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`}
              style={{ animationDelay: `${index * 30}ms` }}
              onMouseDown={(event) => {
                event.stopPropagation();
                handleMouseDown(event, item);
              }}
            >
              <div
                style={{
                  width: '100%',
                  height: '72px',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-subtle)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '8px',
                  background: `linear-gradient(135deg, ${item.color}0A, ${item.color}15)`,
                  position: 'relative',
                  overflow: 'hidden',
                  pointerEvents: 'none',
                }}
              >
                {showThumb ? (
                  <img
                    src={thumbFor(item)}
                    alt={`${item.name}示意图`}
                    className="catalog-thumb"
                    loading="lazy"
                    onError={() => setBrokenThumbs((prev) => new Set(prev).add(item.subType || item.key))}
                  />
                ) : (
                  <span style={{ fontSize: '0.8rem', fontWeight: 700, letterSpacing: '0.08em', pointerEvents: 'none' }}>
                    {item.icon}
                  </span>
                )}
                <div
                  style={{
                    position: 'absolute',
                    right: '8px',
                    bottom: '6px',
                    width: `${Math.min(36, item.width / 5)}px`,
                    height: `${Math.min(26, item.height / 5)}px`,
                    background: item.color,
                    borderRadius: '2px',
                    opacity: 0.15,
                    pointerEvents: 'none',
                  }}
                />
              </div>
              <div
                style={{
                  width: '100%',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  pointerEvents: 'none',
                  padding: '0 2px',
                }}
              >
                <span style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>
                  {item.name}
                </span>
                <span
                  style={{
                    fontSize: '0.68rem',
                    fontWeight: 600,
                    color: 'var(--text-muted)',
                    letterSpacing: '-0.01em',
                  }}
                >
                  {Math.round(item.width)}×{Math.round(item.height)} cm
                </span>
              </div>
            </div>
            );
          })}

          {currentItems.length === 0 && activeTab !== 'walls' && (
            <div
              style={{
                textAlign: 'center',
                color: 'var(--text-muted)',
                fontSize: '0.78rem',
                marginTop: '3rem',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              <div className="empty-state-icon">
                <Search size={20} />
              </div>
              {searchQuery ? '没有匹配的条目' : '暂未开放'}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
