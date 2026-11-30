import { Container, Text, Title } from "@mantine/core";
import { useSearchParams } from "react-router-dom";
import useTitle from "../hooks/useTitle";

export default function BlockedPage() {
  useTitle("Blocked!");
  const [searchParams] = useSearchParams({ reason: "Unknown." });

  return (
    <Container size="xl">
      <Title mb="sm">You are blocked.</Title>
      <Text>You are blocked from accessing Community Solutions.</Text>
      <Text>Reason: "{searchParams.get("reason")}"</Text>
      <Text>Get in touch with an admin to resolve this.</Text>
    </Container>
  );
}
