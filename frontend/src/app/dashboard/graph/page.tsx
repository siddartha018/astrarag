'use client';

import { useEffect, useRef, useState } from 'react';
import api from '@/lib/api';

interface GraphNode {
  id: string;
  name: string;
  label: string;
  val: number;
  description?: string;
  x?: number;
  y?: number;
  vx?: number;
  vy?: number;
}

interface GraphLink {
  source: string;
  target: string;
  type: string;
  description?: string;
}

export default function GraphPage() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [nodes, setNodes] = useState<GraphNode[]>([]);
  const [links, setLinks] = useState<GraphLink[]>([]);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [hoveredNode, setHoveredNode] = useState<GraphNode | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');

  // Interactive Pan and Zoom states
  const [zoomScale, setZoomScale] = useState(0.9);
  const [panX, setPanX] = useState(40);
  const [panY, setPanY] = useState(25);
  const [isPanning, setIsPanning] = useState(false);

  // Dragging state & simulation cooling refs
  const dragNodeRef = useRef<GraphNode | null>(null);
  const alphaRef = useRef<number>(1.0);
  const panStartRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });

  // Fetch live Graph data
  useEffect(() => {
    async function fetchGraph() {
      try {
        const res = await api.get('/graph/data');
        const data = res.data;

        // If there are no nodes in the DB, inject some sample high-tech RAG nodes to demo the premium visualization
        if (!data.nodes || data.nodes.length === 0) {
          const sampleNodes: GraphNode[] = [
            { id: '1', name: 'Google Gemini', label: 'TECHNOLOGY', val: 12, description: 'Google’s next-generation multimodal model powering AstraRAG.' },
            { id: '2', name: 'AstraRAG', label: 'PRODUCT', val: 15, description: 'Enterprise Multi-Tenant Hybrid Graph RAG platform.' },
            { id: '3', name: 'Neo4j Graph', label: 'TECHNOLOGY', val: 10, description: 'NoSQL Graph Database storing entities and relationships.' },
            { id: '4', name: 'Qdrant', label: 'TECHNOLOGY', val: 10, description: 'Vector Database hosting dense semantic embedding vectors.' },
            { id: '5', name: 'PostgreSQL', label: 'TECHNOLOGY', val: 10, description: 'Relational database housing user accounts, messages, and keyword search indexes.' },
            { id: '6', name: 'Enterprise Tenant', label: 'ORGANIZATION', val: 8, description: 'Securely isolated workspace for organization members.' },
            { id: '7', name: 'Multi-Agent', label: 'CONCEPT', val: 8, description: 'Multi-agent orchestration handling complex enterprise queries.' },
          ];

          const sampleLinks: GraphLink[] = [
            { source: '2', target: '1', type: 'INTEGRATES', description: 'AstraRAG integrates Google Gemini for embedding and generation' },
            { source: '2', target: '3', type: 'STORES_RELATIONS', description: 'AstraRAG stores semantic entities in Neo4j' },
            { source: '2', target: '4', type: 'STORES_VECTORS', description: 'AstraRAG stores chunk embeddings in Qdrant' },
            { source: '2', target: '5', type: 'STORES_METADATA', description: 'AstraRAG uses Postgres for users, sessions, and messages' },
            { source: '2', target: '6', type: 'ISOLATED_BY', description: 'AstraRAG enforces tenant separation for data security' },
            { source: '2', target: '7', type: 'ORCHESTRATES', description: 'AstraRAG orchestrates agents to produce high-quality answers' },
          ];

          // Initialize layout positions
          sampleNodes.forEach((node, i) => {
            node.x = 400 + Math.cos(i) * 150;
            node.y = 250 + Math.sin(i) * 150;
            node.vx = 0;
            node.vy = 0;
          });

          setNodes(sampleNodes);
          setLinks(sampleLinks);
        } else {
          // Map DB nodes and assign initial coordinates
          const mappedNodes = data.nodes.map((node: any, i: number) => ({
            ...node,
            x: 400 + Math.cos(i) * 150,
            y: 250 + Math.sin(i) * 150,
            vx: 0,
            vy: 0,
          }));
          setNodes(mappedNodes);
          setLinks(data.links || []);
        }
      } catch (err) {
        console.error('Failed to load graph:', err);
      } finally {
        setLoading(false);
      }
    }

    fetchGraph();
  }, []);

  // Force-directed simulation loop
  useEffect(() => {
    if (nodes.length === 0) return;

    let animationId: number;
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Simulation parameters (tuned to keep everything nicely centered without edge-clumping)
    const k = 0.05; // link attraction constant
    const repForce = 1500; // node repulsion force (reduced from 2200 to prevent spreading outside borders)
    const friction = 0.78; // higher damping/friction (tuned to settle very fast and stop floating around)
    const centerGravity = 0.055; // strong gravity to gather nodes inside center circular viewport

    const minAlpha = 0.005; // settle threshold
    const coolingRate = 0.98; // cooling multiplier

    const step = () => {
      const width = canvas.width;
      const height = canvas.height;
      const centerX = width / 2;
      const centerY = height / 2;

      // Re-heat simulation if user drags a node
      if (dragNodeRef.current) {
        alphaRef.current = 1.0;
      }

      const alpha = alphaRef.current;

      // Update node physics only if simulation is active
      if (alpha > minAlpha) {
        // 1. Calculate repulsion forces between all node pairs
        for (let i = 0; i < nodes.length; i++) {
          const u = nodes[i];
          for (let j = i + 1; j < nodes.length; j++) {
            const v = nodes[j];
            const dx = (v.x ?? 0) - (u.x ?? 0);
            const dy = (v.y ?? 0) - (u.y ?? 0);
            let dist = Math.sqrt(dx * dx + dy * dy);
            if (dist < 1) dist = 1;

            // Coulomb repulsion scaled by alpha cooling factor
            let force = (repForce / (dist * dist)) * alpha;

            // Collision Avoidance Buffer: Strong proximity push under 75px prevents node overlaps
            if (dist < 75) {
              force += (1.5 * (75 - dist)) * alpha;
            }

            const fX = force * (dx / dist);
            const fY = force * (dy / dist);

            if (!dragNodeRef.current || dragNodeRef.current.id !== u.id) {
              u.vx = (u.vx ?? 0) - fX;
              u.vy = (u.vy ?? 0) - fY;
            }
            if (!dragNodeRef.current || dragNodeRef.current.id !== v.id) {
              v.vx = (v.vx ?? 0) + fX;
              v.vy = (v.vy ?? 0) + fY;
            }
          }
        }

        // 2. Calculate attraction forces along links
        links.forEach((link) => {
          const sourceNode = nodes.find((n) => n.id === link.source);
          const targetNode = nodes.find((n) => n.id === link.target);
          if (!sourceNode || !targetNode) return;

          const dx = (targetNode.x ?? 0) - (sourceNode.x ?? 0);
          const dy = (targetNode.y ?? 0) - (sourceNode.y ?? 0);
          const dist = Math.sqrt(dx * dx + dy * dy) || 1;

          // Hooke's Law attraction
          const force = k * dist * alpha;
          const fX = force * (dx / dist);
          const fY = force * (dy / dist);

          if (!dragNodeRef.current || dragNodeRef.current.id !== sourceNode.id) {
            sourceNode.vx = (sourceNode.vx ?? 0) + fX;
            sourceNode.vy = (sourceNode.vy ?? 0) + fY;
          }
          if (!dragNodeRef.current || dragNodeRef.current.id !== targetNode.id) {
            targetNode.vx = (targetNode.vx ?? 0) - fX;
            targetNode.vy = (targetNode.vy ?? 0) - fY;
          }
        });

        // 3. Apply center gravity and update positions
        nodes.forEach((node) => {
          if (dragNodeRef.current && dragNodeRef.current.id === node.id) return;

          // Pull to canvas center
          const dx = centerX - (node.x ?? 0);
          const dy = centerY - (node.y ?? 0);
          node.vx = (node.vx ?? 0) + dx * centerGravity * alpha;
          node.vy = (node.vy ?? 0) + dy * centerGravity * alpha;

          // Update position and apply damping friction
          node.x = (node.x ?? 0) + (node.vx ?? 0);
          node.y = (node.y ?? 0) + (node.vy ?? 0);
          node.vx = (node.vx ?? 0) * friction;
          node.vy = (node.vy ?? 0) * friction;

          // Bound constraints (very loose to prevent boundary crushing, pan & zoom takes care of visual layout)
          if (node.x < -400) node.x = -400;
          if (node.x > width + 400) node.x = width + 400;
          if (node.y < -400) node.y = -400;
          if (node.y > height + 400) node.y = height + 400;
        });

        // Decay alpha (cooling down physics)
        alphaRef.current = alpha * coolingRate;
      }

      // 4. Drawing Phase
      ctx.clearRect(0, 0, width, height);

      // Draw background network grid in screen space (static backing sheet)
      ctx.strokeStyle = 'rgba(99, 102, 241, 0.025)';
      ctx.lineWidth = 1;
      for (let x = 0; x < width; x += 40) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
        ctx.stroke();
      }
      for (let y = 0; y < height; y += 40) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
        ctx.stroke();
      }

      // Save context state and apply PAN & ZOOM matrix translations
      ctx.save();
      ctx.translate(panX, panY);
      ctx.scale(zoomScale, zoomScale);

      // Draw links
      links.forEach((link) => {
        const sourceNode = nodes.find((n) => n.id === link.source);
        const targetNode = nodes.find((n) => n.id === link.target);
        if (!sourceNode || !targetNode) return;

        const isHighlighted =
          hoveredNode?.id === sourceNode.id ||
          hoveredNode?.id === targetNode.id ||
          selectedNode?.id === sourceNode.id ||
          selectedNode?.id === targetNode.id;

        ctx.beginPath();
        ctx.moveTo(sourceNode.x ?? 0, sourceNode.y ?? 0);
        ctx.lineTo(targetNode.x ?? 0, targetNode.y ?? 0);

        if (isHighlighted) {
          ctx.strokeStyle = 'rgba(6, 182, 212, 0.8)';
          ctx.lineWidth = 2.5 / zoomScale; // normalize width on zoom
          ctx.shadowBlur = 8;
          ctx.shadowColor = 'rgba(6, 182, 212, 0.5)';
        } else {
          ctx.strokeStyle = 'rgba(148, 163, 184, 0.08)';
          ctx.lineWidth = 1.0 / zoomScale;
          ctx.shadowBlur = 0;
        }
        ctx.stroke();
        ctx.shadowBlur = 0; // reset glow

        // Draw relationship link labels on hover/highlight
        if (isHighlighted && (sourceNode.x && sourceNode.y && targetNode.x && targetNode.y)) {
          const midX = (sourceNode.x + targetNode.x) / 2;
          const midY = (sourceNode.y + targetNode.y) / 2;
          ctx.fillStyle = 'rgba(18, 18, 26, 0.92)';
          ctx.strokeStyle = 'rgba(6, 182, 212, 0.5)';
          ctx.lineWidth = 1;

          const text = link.type;
          ctx.font = `${Math.max(8, 9 / zoomScale)}px monospace`;
          const textWidth = ctx.measureText(text).width;

          ctx.beginPath();
          ctx.roundRect(midX - textWidth / 2 - 5, midY - 7, textWidth + 10, 14, 4);
          ctx.fill();
          ctx.stroke();

          ctx.fillStyle = '#06b6d4';
          ctx.textAlign = 'center';
          ctx.fillText(text, midX, midY + 3);
        }
      });

      // Draw nodes
      nodes.forEach((node) => {
        const size = node.val + 2;
        const x = node.x ?? 0;
        const y = node.y ?? 0;

        const hasSearch = searchQuery.trim().length > 0;
        const isMatchedBySearch = hasSearch && node.name.toLowerCase().includes(searchQuery.toLowerCase());
        const isHovered = hoveredNode?.id === node.id;
        const isSelected = selectedNode?.id === node.id;

        // Smart Adaptive Occlusion: Only show text label for hovered, selected, matched search, or direct neighbors
        const isNeighbor =
          (selectedNode && links.some((l) => (l.source === node.id && l.target === selectedNode.id) || (l.source === selectedNode.id && l.target === node.id))) ||
          (hoveredNode && links.some((l) => (l.source === node.id && l.target === hoveredNode.id) || (l.source === hoveredNode.id && l.target === node.id)));

        const shouldShowLabel = isSelected || isHovered || isMatchedBySearch || isNeighbor || node.val >= 12;

        let color = '#8b5cf6'; // default
        if (node.label === 'PERSON') color = '#ec4899';
        if (node.label === 'ORGANIZATION') color = '#3b82f6';
        if (node.label === 'TECHNOLOGY') color = '#06b6d4';
        if (node.label === 'PRODUCT') color = '#10b981';
        if (node.label === 'LOCATION') color = '#f59e0b';

        ctx.beginPath();
        ctx.arc(x, y, size, 0, 2 * Math.PI);

        // Neon neon pulse glow
        if (isSelected || isHovered || isMatchedBySearch) {
          ctx.shadowBlur = isMatchedBySearch ? 18 : 14;
          ctx.shadowColor = color;
          ctx.fillStyle = color;
          ctx.strokeStyle = '#ffffff';
          ctx.lineWidth = 2.2;
        } else {
          ctx.shadowBlur = 2;
          ctx.shadowColor = 'rgba(0,0,0,0.3)';
          // Spotlight Dimming Effect: heavy dim on irrelevant nodes if there is a search
          ctx.fillStyle = hasSearch ? color + '15' : color + 'df';
          ctx.strokeStyle = hasSearch ? 'rgba(30, 41, 59, 0.1)' : 'rgba(30, 41, 59, 0.6)';
          ctx.lineWidth = 1.0;
        }

        ctx.fill();
        ctx.stroke();
        ctx.shadowBlur = 0; // reset

        // Draw node name label based on adaptive occlusion
        if (shouldShowLabel) {
          ctx.fillStyle = isSelected || isHovered || isMatchedBySearch ? '#f1f5f9' : '#94a3b8';
          ctx.font = isSelected || isHovered || isMatchedBySearch ? `bold ${10.5 / zoomScale}px sans-serif` : `${9.5 / zoomScale}px sans-serif`;
          ctx.textAlign = 'center';
          ctx.fillText(node.name, x, y - size - 5);
        }
      });

      // Restore pan and zoom matrix back to screen space coordinates
      ctx.restore();

      animationId = requestAnimationFrame(step);
    };

    animationId = requestAnimationFrame(step);
    return () => cancelAnimationFrame(animationId);
  }, [nodes, links, hoveredNode, selectedNode, searchQuery, panX, panY, zoomScale]);

  // Handle resizing
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;

    canvas.width = parent.clientWidth;
    canvas.height = 500;
  }, [loading]);

  // Transform coordinates accounting for Pan and Zoom
  const getTransformedCoords = (clientX: number, clientY: number) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    const x = clientX - rect.left;
    const y = clientY - rect.top;

    return {
      x: (x - panX) / zoomScale,
      y: (y - panY) / zoomScale,
    };
  };

  // Hit test helper
  const getNodeAt = (x: number, y: number): GraphNode | null => {
    for (const node of nodes) {
      const dx = x - (node.x ?? 0);
      const dy = y - (node.y ?? 0);
      const dist = Math.sqrt(dx * dx + dy * dy);
      if (dist <= node.val + 8) {
        return node;
      }
    }
    return null;
  };

  // Mouse Handlers for zoom, pan and dragging
  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const { x, y } = getTransformedCoords(e.clientX, e.clientY);

    const clickedNode = getNodeAt(x, y);
    if (clickedNode) {
      dragNodeRef.current = clickedNode;
      setSelectedNode(clickedNode);
      alphaRef.current = 1.0; // Re-heat simulation
    } else {
      // Start drag-panning
      setIsPanning(true);
      panStartRef.current = { x: e.clientX - panX, y: e.clientY - panY };
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (dragNodeRef.current) {
      const { x, y } = getTransformedCoords(e.clientX, e.clientY);
      dragNodeRef.current.x = x;
      dragNodeRef.current.y = y;
      dragNodeRef.current.vx = 0;
      dragNodeRef.current.vy = 0;
      alphaRef.current = 1.0; // keep simulation hot during dragging
    } else if (isPanning) {
      const newPanX = e.clientX - panStartRef.current.x;
      const newPanY = e.clientY - panStartRef.current.y;
      setPanX(newPanX);
      setPanY(newPanY);
    } else {
      const { x, y } = getTransformedCoords(e.clientX, e.clientY);
      const hovered = getNodeAt(x, y);
      setHoveredNode(hovered);
    }
  };

  const handleMouseUp = () => {
    dragNodeRef.current = null;
    setIsPanning(false);
  };

  // Zoom overlay controls
  const handleZoomIn = () => setZoomScale((prev) => Math.min(3.0, prev * 1.15));
  const handleZoomOut = () => setZoomScale((prev) => Math.max(0.4, prev / 1.15));
  const handleResetView = () => {
    setZoomScale(0.9);
    setPanX(40);
    setPanY(25);
    alphaRef.current = 1.0; // re-settle nicely
  };

  // Filter nodes for search helper
  const filteredNodes = nodes.filter((n) =>
    n.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold bg-gradient-to-r from-cyan-400 to-indigo-400 bg-clip-text text-transparent">
            Knowledge Graph Explorer
          </h1>
          <p className="text-text-secondary text-sm mt-1">
            Explore extracted semantic entities, topics, and relationships inside Neo4j.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        {/* Visualization area */}
        <div className="xl:col-span-3 glass-card p-4 relative flex flex-col justify-between overflow-hidden" style={{ minHeight: '520px' }}>
          {loading ? (
            <div className="absolute inset-0 flex items-center justify-center bg-background/50 backdrop-blur-sm z-10">
              <div className="flex flex-col items-center space-y-4">
                <div className="w-12 h-12 border-4 border-primary border-t-transparent rounded-full animate-spin"></div>
                <p className="text-text-secondary text-sm font-semibold">Querying Neo4j Graph...</p>
              </div>
            </div>
          ) : null}

          {/* Interactive Canvas container */}
          <div className="w-full h-[500px] rounded-xl bg-[#09090e]/95 border border-border/30 relative overflow-hidden shadow-inner">
            <canvas
              ref={canvasRef}
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
              onMouseLeave={handleMouseUp}
              className={`w-full h-full block bg-[#09090e]/80 select-none ${
                isPanning ? 'cursor-grabbing' : hoveredNode ? 'cursor-pointer' : 'cursor-grab'
              }`}
            />

            {/* Premium Floating Zoom / Pan Toolbar */}
            <div className="absolute top-4 right-4 flex items-center bg-surface/85 backdrop-blur-md rounded-lg border border-border/60 shadow-lg p-1.5 space-x-1 select-none">
              <button
                onClick={handleZoomIn}
                className="w-8 h-8 rounded-md bg-surface border border-border/50 text-text-primary hover:bg-surface-elevated hover:text-primary transition-all text-sm font-bold"
                title="Zoom In"
              >
                ＋
              </button>
              <button
                onClick={handleZoomOut}
                className="w-8 h-8 rounded-md bg-surface border border-border/50 text-text-primary hover:bg-surface-elevated hover:text-primary transition-all text-sm font-bold"
                title="Zoom Out"
              >
                －
              </button>
              <button
                onClick={handleResetView}
                className="px-2 h-8 rounded-md bg-surface border border-border/50 text-xs font-semibold text-text-secondary hover:bg-surface-elevated hover:text-primary transition-all"
                title="Reset Viewport"
              >
                ⟲ Reset
              </button>
            </div>

            {/* Instruction tooltip overlay */}
            <div className="absolute bottom-4 left-4 bg-surface/85 backdrop-blur-md px-3 py-2 rounded-lg border border-border/40 text-[10px] text-text-secondary flex items-center space-x-2 pointer-events-none select-none">
              <span>🖐️ Drag canvas to PAN</span>
              <span className="text-border/40">|</span>
              <span>🖱️ Drag nodes to PULL</span>
              <span className="text-border/40">|</span>
              <span>⚡ Click to inspect</span>
            </div>
          </div>
        </div>

        {/* Floating Sidebar Detail Card */}
        <div className="xl:col-span-1 flex flex-col space-y-4">
          <div className="glass-card p-6 flex-1 flex flex-col justify-between overflow-hidden" style={{ maxHeight: '532px' }}>
            <div className="space-y-4 flex-1 flex flex-col min-h-0">
              <h2 className="text-lg font-bold text-text-primary border-b border-border/40 pb-3">
                {selectedNode ? 'Entity Properties' : 'Graph Explorer'}
              </h2>

              {/* High-tech search bar */}
              <div>
                <label className="block text-[10px] font-bold text-text-muted uppercase tracking-wider mb-1.5">Search Network</label>
                <div className="relative">
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search entities (e.g., Gemini)..."
                    className="input-field text-xs py-2.5 pl-8 pr-8 w-full rounded-lg bg-surface/40 border border-border/60 focus:border-primary text-text-primary placeholder:text-text-muted"
                  />
                  <span className="absolute left-2.5 top-3.5 text-[10px]">🔍</span>
                  {searchQuery && (
                    <button onClick={() => setSearchQuery('')} className="absolute right-2.5 top-3.5 text-text-muted hover:text-text-primary text-[10px]">
                      ✕
                    </button>
                  )}
                </div>
              </div>

              {/* Filtered entities selector list */}
              {searchQuery.trim().length > 0 && (
                <div className="space-y-1.5 max-h-36 overflow-y-auto pr-1 border-b border-border/20 pb-3">
                  <p className="text-[9px] font-mono uppercase tracking-wider text-text-muted">Matches ({filteredNodes.length})</p>
                  {filteredNodes.length === 0 ? (
                    <p className="text-xs text-text-muted italic">No matching entities.</p>
                  ) : (
                    filteredNodes.map((node) => {
                      let tagColor = 'border-violet-500/30 text-violet-400 bg-violet-500/5';
                      if (node.label === 'PERSON') tagColor = 'border-pink-500/30 text-pink-400 bg-pink-500/5';
                      if (node.label === 'ORGANIZATION') tagColor = 'border-blue-500/30 text-blue-400 bg-blue-500/5';
                      if (node.label === 'TECHNOLOGY') tagColor = 'border-cyan-500/30 text-cyan-400 bg-cyan-500/5';
                      if (node.label === 'PRODUCT') tagColor = 'border-emerald-500/30 text-emerald-400 bg-emerald-500/5';
                      if (node.label === 'LOCATION') tagColor = 'border-amber-500/30 text-amber-400 bg-amber-500/5';

                      return (
                        <button
                          key={node.id}
                          onClick={() => {
                            setSelectedNode(node);
                            alphaRef.current = 1.0; // re-heat simulation to highlight
                          }}
                          className={`flex items-center justify-between px-2.5 py-1.5 w-full rounded-md text-left text-xs transition-all border ${
                            selectedNode?.id === node.id
                              ? 'bg-primary/20 border-primary text-primary-light font-bold shadow-glow'
                              : 'bg-surface/30 border-border/40 hover:bg-surface/60 hover:border-border text-text-secondary'
                          }`}
                        >
                          <span className="truncate mr-1">{node.name}</span>
                          <span className={`text-[8px] px-1 rounded uppercase font-bold border flex-shrink-0 ${tagColor}`}>{node.label}</span>
                        </button>
                      );
                    })
                  )}
                </div>
              )}

              {/* Selected Node details or Stats */}
              <div className="overflow-y-auto flex-1 min-h-0 pr-1">
                {selectedNode ? (
                  <div className="space-y-4 animate-fade-in">
                    <div>
                      <span className="text-[10px] font-mono tracking-wider text-text-secondary uppercase">
                        Entity Name
                      </span>
                      <h3 className="text-sm font-bold text-text-primary mt-0.5">
                        {selectedNode.name}
                      </h3>
                    </div>

                    <div>
                      <span className="text-[10px] font-mono tracking-wider text-text-secondary uppercase">
                        Classification Type
                      </span>
                      <div className="mt-1">
                        <span className="px-2 py-0.5 text-xs font-semibold rounded-md bg-accent/10 border border-accent/25 text-accent">
                          {selectedNode.label}
                        </span>
                      </div>
                    </div>

                    <div>
                      <span className="text-[10px] font-mono tracking-wider text-text-secondary uppercase">
                        Semantic Summary
                      </span>
                      <p className="text-xs text-text-secondary mt-1 leading-relaxed">
                        {selectedNode.description || 'No description extracted for this entity yet.'}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4 text-text-secondary">
                    <p className="text-xs leading-relaxed">
                      Click any node inside the network map or search for specific keywords to inspect extracted property values.
                    </p>

                    <div className="grid grid-cols-2 gap-3 pt-1">
                      <div className="p-3 bg-surface/40 rounded-xl border border-border/20">
                        <span className="text-[10px] font-mono text-text-secondary block">Total Nodes</span>
                        <span className="text-xl font-bold text-text-primary mt-1 block">
                          {nodes.length}
                        </span>
                      </div>
                      <div className="p-3 bg-surface/40 rounded-xl border border-border/20">
                        <span className="text-[10px] font-mono text-text-secondary block">Relations</span>
                        <span className="text-xl font-bold text-text-primary mt-1 block">
                          {links.length}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Entity categorization color guide */}
            <div className="mt-4 border-t border-border/40 pt-4 flex-shrink-0">
              <h4 className="text-[9px] font-mono tracking-wider text-text-secondary uppercase mb-2">
                Entity Types Legend
              </h4>
              <div className="flex flex-wrap gap-1">
                {[
                  { name: 'PERSON', color: 'bg-[#ec4899]' },
                  { name: 'ORGANIZATION', color: 'bg-[#3b82f6]' },
                  { name: 'TECHNOLOGY', color: 'bg-[#06b6d4]' },
                  { name: 'PRODUCT', color: 'bg-[#10b981]' },
                  { name: 'LOCATION', color: 'bg-[#f59e0b]' },
                  { name: 'CONCEPT', color: 'bg-[#8b5cf6]' },
                ].map((tag) => (
                  <span
                    key={tag.name}
                    className="inline-flex items-center space-x-1.5 px-2 py-0.5 rounded-md bg-surface/60 border border-border/40 text-[9px] font-semibold text-text-primary"
                  >
                    <span className={`w-1.5 h-1.5 rounded-full ${tag.color}`}></span>
                    <span>{tag.name}</span>
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
