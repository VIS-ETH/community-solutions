import { Button, Group, Modal, Textarea } from "@mantine/core";
import { useState } from "react";

const MandateReasonModal: React.FC<{
  title: string | null;
  opened: boolean;
  message: string;
  confirmLabel: string;
  confirmColor?: string;
  onClose: () => void;
  onConfirm: (reason: string) => void;
}> = ({
  title,
  opened,
  message,
  confirmLabel,
  confirmColor,
  onClose,
  onConfirm,
}) => {
  const [reason, setReason] = useState("");
  const close = () => {
    setReason("");
    onClose();
  };
  return (
    <Modal opened={opened} onClose={close} title={title}>
      {message}
      <Textarea
        mt="sm"
        label="Reason"
        required
        autosize
        minRows={2}
        value={reason}
        onChange={e => setReason(e.currentTarget.value)}
      />
      <Group justify="right" mt="md">
        <Button variant="default" onClick={close}>
          Cancel
        </Button>
        <Button
          color={confirmColor}
          disabled={reason.trim() === ""}
          onClick={() => {
            onConfirm(reason);
            close();
          }}
        >
          {confirmLabel}
        </Button>
      </Group>
    </Modal>
  );
};

export default MandateReasonModal;
