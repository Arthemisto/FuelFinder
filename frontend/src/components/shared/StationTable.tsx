import { MapPin } from 'lucide-react'

import type { Station } from '../../types/station'

type StationTableProps = {
  stations: Station[]
  onShowOnMap?: (stationId: number) => void
}

export function StationTable({ stations, onShowOnMap }: StationTableProps) {
  return (
    <table className="station-table" role="table" aria-label="Fuel stations">
      <thead role="rowgroup">
        <tr role="row">
          <th scope="col">Station name</th>
          <th scope="col">Address</th>
          <th scope="col">Price</th>
          <th scope="col">Last update</th>
        </tr>
      </thead>

      <tbody role="rowgroup">
        {stations.map((station) => (
          <tr key={station.id} role="row">
            <td className="station-name-cell" data-label="Station" role="cell">
              <div>
                <strong>{station.name}</strong>
                <span>{station.brand}</span>
              </div>
            </td>

            <td className="station-location-cell" data-label="Address" role="cell">
              <div className="station-address-cell">
                <span>
                  {station.address}, {station.city}
                </span>

                {onShowOnMap && (
                  <button
                    type="button"
                    className="table-map-button icon-action"
                    onClick={() => onShowOnMap(station.id)}
                  >
                    <MapPin aria-hidden="true" size={16} strokeWidth={2.5} />
                    <span>Map</span>
                  </button>
                )}
              </div>
            </td>

            <td className="station-price-cell" data-label="Price" role="cell">
              {station.price.toFixed(3)} {station.currency}
            </td>

            <td className="station-updated-cell" data-label="Updated" role="cell">{station.lastUpdate}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
