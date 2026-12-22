import { useEffect, useRef } from "react";
import { Map } from "maplibre-gl";
import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  useMap,
  useMapEvents,
} from "react-maplibre-gl";

import "maplibre-gl/dist/maplibre-gl.css";

const MAPBOX_STYLE = "https://api.mapbox.com/styles/v1/mapbox/streets-v12.html";

export function MapaComponent({
  coordenadasIniciales,
  onClick,
}: {
  coordenadasIniciales: {
    latitud: number;
    longitud: number;
  };
  onClick?: (coordenadas: {
    latitud: number;
    longitud: number;
  }) => void;
}) {
  const mapRef = useRef<Map | null>(null);
  const apiRef = useRef<any>(null);

  useEffect(() => {
    if (apiRef.current) {
      apiRef.current.setStyle(MAPBOX_STYLE);
      apiRef.current.flyTo(
        [coordenadasIniciales.longitud, coordenadasIniciales.latitud],
        13,
        { duration: 1000 }
      );
    }
  }, [coordenadasIniciales]);

  useMapEvents({
    click(event: any) {
      const { lat, lng } = event.latlng;
      onClick?.({ latitud: lat, longitud: lng });
    },
  });

  return null;
}

export function MarcadorActual({ latitud, longitud }) {
  const MapMarker = Marker;

  return (
    <MapMarker
      coordinate={[longitud, latitud]}
      anchor="bottom"
      rotation={0}
    >
      <div
        style={{
          width: "26px",
          height: "26px",
          backgroundColor: "#3b82f6",
          borderRadius: "50%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "white",
          fontWeight: "bold",
          fontSize: "12px",
        }}
      >
        Yo
      </div>
    </MapMarker>
  );
}

export function MarcadorDestino({
  numero,
  latitud,
  longitud,
  visitado,
}: {
  numero: number;
  latitud: number;
  longitud: number;
  visitado: boolean;
}) {
  const MapMarker = Marker;

  const iconColor = visitado ? "#10b981" : "#f59e0b";

  return (
    <MapMarker
      coordinate={[longitud, latitud]}
      anchor="bottom"
    >
      <div
        style={{
          width: "40px",
          height: "40px",
          border: "3px solid white",
          borderRadius: "50%",
          backgroundColor: iconColor,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "white",
          fontWeight: "bold",
          fontSize: "16px",
          textAlign: "center",
          boxShadow: "0 2px 4px rgba(0,0,0,0.3)",
        }}
      >
        {String(numero).padStart(2, "0")}
      </div>
    </MapMarker>
  );
}