import React from 'react';

/**
 * Area shell shared by Dashboard and the entity list.
 *
 * ``variant="panel"`` keeps the Dashboard panel markup (``.panel.dash-area``);
 * ``variant="section"`` keeps the entity page's room section headings.
 */
export default function AreaCard({ name, count = 0, variant = 'panel', children }) {
  if (variant === 'section') {
    return (
      <section className="room-section ha-area-card" data-testid={`area-card-${name}`}>
        <h3 className="room-title">
          {name}
          <span>{count} 个实体</span>
        </h3>
        {children}
      </section>
    );
  }

  return (
    <section className="panel dash-area ha-area-card" data-testid={`area-card-${name}`}>
      <div className="panel-heading-inline">
        <h3>{name}</h3>
        <span className="muted">{count} 个实体</span>
      </div>
      {children}
    </section>
  );
}
