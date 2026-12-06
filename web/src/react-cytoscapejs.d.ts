/** react-cytoscapejs v2 ships without type definitions — local declaration
 *  matching the v2.0.0 runtime API (elements / stylesheet / layout / cy
 *  callback; click events are bound on the instance inside `cy`). */
declare module 'react-cytoscapejs' {
  import type { ComponentType, CSSProperties } from 'react';
  import type * as cytoscape from 'cytoscape';

  export interface CytoscapeElement {
    data: Record<string, unknown>;
    position?: { x: number; y: number };
    selected?: boolean;
    selectable?: boolean;
    locked?: boolean;
    grabbable?: boolean;
    classes?: string[];
    scratch?: Record<string, unknown>;
  }

  export interface ReactCytoscapejsProps {
    id?: string;
    className?: string;
    /** expose the live instance on window[global] */
    global?: string;
    style?: CSSProperties;
    /** flat array — cytoscape infers node vs edge from source/target in data */
    elements: CytoscapeElement[];
    stylesheet?: cytoscape.Css.StylesheetStyle[];
    layout?: cytoscape.LayoutOptions;
    pan?: { x: number; y: number };
    zoom?: number;
    panningEnabled?: boolean;
    userPanningEnabled?: boolean;
    minZoom?: number;
    maxZoom?: number;
    zoomingEnabled?: boolean;
    userZoomingEnabled?: boolean;
    boxSelectionEnabled?: boolean;
    autoungrabify?: boolean;
    autolock?: boolean;
    autounselectify?: boolean;
    /** called with the live cytoscape.Core on mount and on every update */
    cy?: (instance: cytoscape.Core) => void;
  }

  const CytoscapeComponent: ComponentType<ReactCytoscapejsProps>;
  export default CytoscapeComponent;
}
