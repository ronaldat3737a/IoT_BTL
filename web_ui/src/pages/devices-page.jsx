import { Cpu, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api/client'
import {
  Button,
  ConfirmModal,
  EmptyNote,
  ErrorNote,
  LoadingNote,
  Modal,
  OnlineDot,
  PageHeader,
  TableScroll,
  TextField,
  inputClass,
} from '../components/ui'
import { useToast } from '../components/toast'
import { useLiveEvents } from '../hooks/use-live-events'
import { useResource } from '../hooks/use-resource'
import { formatDateTime } from '../lib/format'

const REFRESH_MS = 30000
const DEVICE_ID_REGEX = /^[A-Za-z0-9_-]{1,37}$/

function DeviceFormModal({ device, onClose, onSaved }) {
  const editing = Boolean(device)
  const toast = useToast()
  const [deviceId, setDeviceId] = useState(device?.device_id ?? '')
  const [name, setName] = useState(device?.name ?? '')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (!editing && !DEVICE_ID_REGEX.test(deviceId.trim())) {
      setError('DEVICE_ID chỉ gồm chữ, số, dấu gạch ngang, gạch dưới, tối đa 37 ký tự')
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (editing) {
        await api.put(`/api/devices/${device.id}`, { name })
        toast.success('Đã lưu thay đổi')
      } else {
        await api.post('/api/devices', { device_id: deviceId.trim(), name })
        toast.success('Đã thêm thiết bị')
      }
      await onSaved()
      onClose()
    } catch (caught) {
      setError(caught.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? 'Đổi tên thiết bị' : 'Thêm thiết bị'} onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <TextField
          label="DEVICE_ID"
          required
          disabled={editing}
          hint="Phải trùng với Device ID đã nhập trên thiết bị."
          value={deviceId}
          onChange={(event) => setDeviceId(event.target.value)}
        />
        <TextField
          label="Tên thiết bị"
          required
          placeholder="Kiosk cửa phòng D3-101"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <ErrorNote>{error}</ErrorNote>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>Hủy</Button>
          <Button type="submit" variant="primary" disabled={busy}>
            {editing ? 'Lưu thay đổi' : 'Thêm thiết bị'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

export default function DevicesPage() {
  const toast = useToast()
  const [modal, setModal] = useState(null)
  const { data: devices, error, reload } = useResource(() => api.get('/api/devices'), 'devices')
  const rooms = useResource(() => api.get('/api/exam-rooms'), 'rooms')

  useLiveEvents('/ws/dashboard', (event) => {
    if (event.event === 'device_status' || event.event === 'reconnected') reload()
  })

  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS)
    return () => clearInterval(timer)
  }, [reload])

  async function assignRoom(device, value) {
    try {
      await api.put(`/api/devices/${device.id}/room`, { room_id: value ? Number(value) : null })
      await reload()
      toast.success(value ? `Đã gán ${device.name} vào phòng` : `Đã bỏ gán ${device.name}`)
    } catch (caught) {
      toast.error(caught.message)
    }
  }

  async function deleteDevice(device) {
    await api.delete(`/api/devices/${device.id}`)
    toast.success(`Đã xóa ${device.name}`)
    await reload()
  }

  const closeModal = () => setModal(null)

  return (
    <>
      <PageHeader
        title="Thiết bị"
        description="Kiosk hiện online khi đã mở khóa và gửi heartbeat trong 90 giây gần nhất."
      >
        <Button variant="primary" onClick={() => setModal({ type: 'create' })}>
          <Plus aria-hidden="true" className="size-4" />
          Thêm thiết bị
        </Button>
      </PageHeader>

      <ErrorNote>{error}</ErrorNote>
      {!devices && !error && <LoadingNote />}

      {devices && devices.length === 0 && <EmptyNote framed icon={Cpu}>Chưa có thiết bị nào. Hãy thêm theo DEVICE_ID của kiosk.</EmptyNote>}

      {devices && devices.length > 0 && (
        <TableScroll>
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Tên thiết bị</th>
                <th scope="col">DEVICE_ID</th>
                <th scope="col">Trạng thái</th>
                <th scope="col">Lần cuối thấy</th>
                <th scope="col">Firmware</th>
                <th scope="col">Phòng</th>
                <th scope="col">
                  <span className="sr-only">Thao tác</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {devices.map((device) => (
                <tr key={device.id}>
                  <td className="font-medium">{device.name}</td>
                  <td className="whitespace-nowrap">{device.device_id}</td>
                  <td>
                    <OnlineDot online={device.is_online} />
                  </td>
                  <td className="whitespace-nowrap text-sm text-ink-soft">
                    {device.last_seen ? formatDateTime(device.last_seen) : 'Chưa từng kết nối'}
                  </td>
                  <td>{device.fw_version}</td>
                  <td>
                    <select
                      aria-label={`Phòng của ${device.name}`}
                      className={`${inputClass} w-auto min-w-36`}
                      value={device.assigned_room_id ?? ''}
                      onChange={(event) => assignRoom(device, event.target.value)}
                    >
                      <option value="">Chưa gán phòng</option>
                      {(rooms.data ?? []).map((room) => (
                        <option key={room.id} value={room.id}>
                          {room.room_name}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="text-right whitespace-nowrap">
                    <Button variant="quiet" onClick={() => setModal({ type: 'edit', device })}>
                      Đổi tên
                    </Button>{' '}
                    <Button variant="danger-quiet" onClick={() => setModal({ type: 'delete', device })}>
                      Xóa
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}

      {modal?.type === 'create' && <DeviceFormModal onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'edit' && <DeviceFormModal device={modal.device} onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'delete' && (
        <ConfirmModal
          title="Xóa thiết bị?"
          message={`${modal.device.name} sẽ bị xóa khỏi danh sách. Khi quét, thiết bị này sẽ nhận phản hồi "chưa gán phòng" cho tới khi được thêm lại.`}
          confirmLabel="Xóa thiết bị"
          onConfirm={() => deleteDevice(modal.device)}
          onClose={closeModal}
        />
      )}
    </>
  )
}
